
import requests
import sys
import datetime

API_URL = "http://localhost:8001"
SESSION_ID = 2

def test_dashboard():
    with open("test_dashboard_output.txt", "w") as f:
        f.write(f"Testing dashboard for session {SESSION_ID} at {datetime.datetime.now()}\n")
        try:
            response = requests.get(f"{API_URL}/api/risk/sessions/{SESSION_ID}/dashboard")
            f.write(f"Status Code: {response.status_code}\n")
            if response.status_code != 200:
                f.write(f"Error: {response.text}\n")
            else:
                f.write("Dashboard data loaded successfully!\n")
                f.write(str(response.json()) + "\n")
        except Exception as e:
            f.write(f"Connection failed: {e}\n")

if __name__ == "__main__":
    test_dashboard()
