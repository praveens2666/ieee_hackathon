from data_simulator import simulate_machines
from compliance_checker import validate_compliance
from ml_predictor import MLPredictor
from gemini_handler import get_repair_suggestions
import importlib.util
import pathlib
import time
import os
import datetime
import json
import re


def load_env_file_if_present():
    """Load key=value pairs from InvenTree/.env into os.environ if not already set.

    This helps when the user edits the .env file but doesn't export variables into the shell.
    It is conservative and will not overwrite existing environment variables.
    """
    try:
        repo_root = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree'
        env_path = repo_root / '.env'
        if not env_path.exists():
            return

        with open(env_path, 'r', encoding='utf-8') as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' not in line:
                    continue
                key, val = line.split('=', 1)
                key = key.strip()
                # remove inline comments
                if '#' in val:
                    val = val.split('#', 1)[0]
                # strip whitespace and surrounding quotes
                val = val.strip()
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]
                val = val.strip()
                # do not overwrite existing env vars
                if key and key not in os.environ:
                    os.environ[key] = val
    except Exception as e:
        print(f"Warning: failed to load .env file: {e}")


# Load .env early so other modules read the values
load_env_file_if_present()


# Load InvenTree so.py dynamically (no need to modify PYTHONPATH)
def load_so_module():
    so_path = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree' / 'so.py'
    spec = importlib.util.spec_from_file_location('inven_tree_so', str(so_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


so = load_so_module()


def load_schedule_module():
    sched_path = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree' / 'schedule.py'
    spec = importlib.util.spec_from_file_location('inven_tree_schedule', str(sched_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


schedule = load_schedule_module()


def load_email_module():
    email_path = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree' / 'send_order_csv_email.py'
    spec = importlib.util.spec_from_file_location('inven_tree_email', str(email_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


email_module = load_email_module()

def main():
    predictor = MLPredictor()
    machine_gen = simulate_machines(machine_count=5, iterations=1)  # 5 iterations

    machine_states = {}

    for batch in machine_gen:
        for data in batch:
            machine_id = data["machine_id"]

            # Compliance check
            compliance = validate_compliance(data)

            # ML prediction
            failure_type = predictor.predict(data)

            # Gemini suggestions
            repair_list = get_repair_suggestions(data["machine_type"], data, failure_type)

            # Store state
            machine_states[machine_id] = {
                "input_data": data,
                "compliance": compliance,
                "failure_type": failure_type,
                "repairs": repair_list,
            }

            # Display
            print(f"--- {machine_id} ---")
            print("Compliance:", compliance)
            print("Predicted Failure:", failure_type)
            print("Repairs:", repair_list)
            print("--------------------\n")

            # --- Create sales orders in InvenTree for this machine ---
            try:
                # repair_list may be a string or list depending on gemini output
                res = so.process_repairs_for_machine(machine_id, repair_list)
                print(f"SO result for {machine_id}:", res)
                # store mapping for scheduling
                machine_states[machine_id]["so_result"] = res

                # --- Attempt to fetch and email the sales-order CSV to the customer ---
                try:
                    # resolve order and company info robustly
                    order = None
                    if isinstance(res, dict):
                        order = res.get('order')

                    order_index = None
                    company_pk = None
                    if isinstance(order, dict):
                        # company/customer id
                        company_pk = order.get('customer') or order.get('customer_id') or order.get('company') or order.get('company_id')
                        # Prefer the authoritative primary key (pk) for exports
                        if order.get('pk'):
                            order_index = order.get('pk')
                        else:
                            # try to extract trailing digits from reference like 'SO-0090' only as fallback
                            ref = order.get('reference') or order.get('reference_text') or order.get('ref')
                            if ref:
                                m = re.search(r"(\d+)$", str(ref))
                                if m:
                                    try:
                                        order_index = int(m.group(1))
                                    except Exception:
                                        order_index = None

                    # fallback to res if the function returned a bare pk
                    if not order_index:
                        order_index = res if isinstance(res, int) else None

                    print(f"Debug: chosen order_index={order_index}, company_pk={company_pk}")

                    if company_pk and order_index:
                        try:
                            company_email = email_module.fetch_company_email(company_pk)
                            if company_email:
                                csv_bytes = email_module.fetch_order_csv(order_index)
                                if csv_bytes:
                                    subject = f"Sales Order Export - Order {order_index}"
                                    body = f"Attached is the sales order CSV for order {order_index}."
                                    # Email helper expects: to_email, subject, body, attachment_bytes, filename, smtp_host, smtp_port, smtp_user, smtp_password, from_email
                                    smtp_host = os.getenv('SMTP_HOST')
                                    smtp_port = int(os.getenv('SMTP_PORT', '587'))
                                    smtp_user = os.getenv('SMTP_USER')
                                    smtp_pass = os.getenv('SMTP_PASSWORD')
                                    from_email = os.getenv('FROM_EMAIL', smtp_user)
                                    email_module.send_email_with_attachment(company_email, subject, body, csv_bytes, f"sales-order-{order_index}.csv", smtp_host, smtp_port, smtp_user, smtp_pass, from_email)
                                    print(f"Sent order CSV to {company_email} for order {order_index}")
                                else:
                                    print(f"No CSV fetched for order {order_index}")
                            else:
                                print(f"No company email found for company id {company_pk}")
                        except Exception as e:
                            print(f"Failed to fetch/email order CSV for order {order_index}: {e}")
                    else:
                        print(f"Skipping email: missing company ({company_pk}) or order_index ({order_index})")
                except Exception as e:
                    print(f"Failed to send order CSV email for {machine_id}: {e}")
            except Exception as e:
                print(f"Failed to create SO for {machine_id}: {e}")

        # Simulate per-second loop
        time.sleep(1)

    print("✅ Simulation completed.")

    # Build mapping for scheduling: map machine -> {order_pk, missing_parts, target_date, location}
    mapping = {}
    for mid, state in machine_states.items():
        sores = state.get("so_result") or {}
        if not sores:
            continue
        order = sores.get("order")
        order_pk = order.get("pk") if isinstance(order, dict) else order
        missing = sores.get("missing_parts") or sores.get("missing") or []
        # prefer the SO target_date if available, otherwise allow env/default
        order_target = None
        if isinstance(order, dict):
            order_target = order.get("target_date")
        default_target = os.getenv("DEFAULT_TARGET_DATE")
        if not default_target:
            default_target = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        chosen_target = order_target or default_target
        mapping[mid] = {"order_pk": order_pk, "missing_parts": missing, "target_date": chosen_target, "location": os.getenv("USER_LOCATION", "avadi")}

    if mapping:
        try:
            # build staff list path relative to repo root
            staff_csv = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree' / 'staff_dataset.csv'
            staff = schedule.load_staff(str(staff_csv))
            tasks = schedule.build_tasks(mapping)
            sched = schedule.schedule_tasks_multi_day(staff, tasks)
            print("Schedule result:")
            print(sched)
            # save mapping and schedule CSV in InvenTree folder
            repo_it = pathlib.Path(__file__).resolve().parents[1] / 'InvenTree'
            mapping_file = repo_it / 'last_mapping.json'
            csv_file = repo_it / 'schedule_output.csv'
            try:
                with open(mapping_file, 'w', encoding='utf-8') as fh:
                    json.dump(mapping, fh, indent=2)
                schedule.write_schedule_csv(sched, str(csv_file))
                print(f"Wrote mapping to {mapping_file} and schedule CSV to {csv_file}")
            except Exception as e:
                print(f"Failed to save mapping or CSV: {e}")
        except Exception as e:
            print(f"Failed to run scheduler: {e}")

if __name__ == "__main__":
    main()
