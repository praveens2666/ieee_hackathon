import google.generativeai as genai

GEMINI_API_KEY = "AIzaSyCwnFgPBBf6vphzWBLuWRUeo36pdkNXlcw"  # <-- Replace with your key
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")
else:
    model = None

def get_repair_suggestions(machine_type, input_data, failure_type):
    if failure_type.lower() == "no failure":
        return ["No repairs needed"]

    if model:
        prompt = f"""
You are an expert in industrial machine maintenance.

Machine Type: {machine_type}
Input Data: {input_data}
Predicted Failure Type: {failure_type}

based on the above information, suggest a list of specific parts that may need repair or replacement to address the predicted failure. Provide the list in a clear format -> [component1,component2,component3] . No need of reasoning and also explaination, just provide the list of components only.
"""

        response = model.generate_content(prompt)
        return [line.strip() for line in response.text.strip().split("\n") if line.strip()]
    else:
        # Mock suggestions if API not available
        return ["Hydraulic Pump", "Pressure Valves", "Hoses and Seals"]
