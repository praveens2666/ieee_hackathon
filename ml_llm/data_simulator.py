import random
import time

MACHINE_TYPES = ["angle_cutting", "cutting", "bending"]

def generate_machine_data(machine_id):
    return {
        "machine_id": machine_id,
        "timestamp": time.strftime("%d-%m-%Y %H:%M:%S"),
        "machine_type": random.choice(MACHINE_TYPES),
        "rotation_speed": random.randint(700, 2200),
        "torque": round(random.uniform(40, 205), 2),
        "power_consumption": round(random.uniform(10, 25), 2),
        "vibration_x": round(random.uniform(0, 0.8), 3),
        "vibration_y": round(random.uniform(0, 0.8), 3),
        "temperature": round(random.uniform(80, 135), 2),
        "acoustic_signal": round(random.uniform(30, 70), 2),
        "hydraulic_pressure": round(random.uniform(0, 160), 2),
        "lubrication_level": round(random.uniform(0, 100), 2),
        "tool_wear": round(random.uniform(0, 100), 2),
        "operating_hours": random.randint(200, 1000),
        "environment_temp": round(random.uniform(20, 35), 2),
    }

def simulate_machines(machine_count=5, iterations=5):
    machine_ids = [f"machine_{i+1}" for i in range(machine_count)]
    for _ in range(iterations):
        data_batch = [generate_machine_data(mid) for mid in machine_ids]
        yield data_batch
