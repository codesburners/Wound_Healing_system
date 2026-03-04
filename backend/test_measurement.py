
import requests
import json
import random
import traceback
import sys

API_URL = "http://localhost:8001"
SESSION_ID = 2

def test_add_measurement():
    with open("test_measurement_log.txt", "w") as f:
        f.write("Testing adding measurement...\n")
        
        annotation = {
            "points": [
                [100, 100],
                [110, 100],
                [110, 110],
                [100, 110] 
            ]
        }
        
        payload = {
            "session_id": SESSION_ID,
            "image_id": random.randint(1, 1000),
            "annotation_data": annotation
        }
        
        try:
            response = requests.post(f"{API_URL}/api/wounds/measurements", json=payload)
            f.write(f"Status Code: {response.status_code}\n")
            f.write(f"Response: {response.text}\n")
            
            if response.status_code == 200:
                f.write("Measurement created successfully!\n")
                return True
            else:
                f.write("Failed to create measurement.\n")
                return False
                
        except Exception as e:
            f.write(f"Connection failed: {e}\n")
            traceback.print_exc(file=f)
            return False

def test_dashboard_after_measurement():
    with open("test_measurement_log.txt", "a") as f:
        f.write("\nVerifying dashboard data...\n")
        try:
            response = requests.get(f"{API_URL}/api/risk/sessions/{SESSION_ID}/dashboard")
            if response.status_code == 200:
                data = response.json()
                f.write(f"Dashboard loaded. Measurements count: {len(data['measurements'])}\n")
                f.write(f"Latest risk: {data['latest_risk']}\n")
            else:
                f.write(f"Dashboard failed: {response.text}\n")
        except Exception as e:
             f.write(f"Dashboard check failed: {e}\n")

if __name__ == "__main__":
    if test_add_measurement():
        test_dashboard_after_measurement()
