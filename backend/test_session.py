
import requests
import json
import sys

API_URL = "http://localhost:8000"

def test_create_session():
    with open("test_session_output.txt", "w") as f:
        f.write("Testing session creation...\n")
        payload = {"session_name": "Test Session"}
        try:
            response = requests.post(f"{API_URL}/api/sessions/", json=payload)
            f.write(f"Status Code: {response.status_code}\n")
            f.write(f"Response: {response.text}\n")
            if response.status_code == 200:
                f.write("Session created successfully!\n")
            else:
                f.write("Failed to create session.\n")
        except Exception as e:
            f.write(f"Error connecting to API: {e}\n")

if __name__ == "__main__":
    test_create_session()
