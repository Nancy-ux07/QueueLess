import requests
from concurrent.futures import ThreadPoolExecutor

URL = "http://127.0.0.1:8000/tokens/1"

def generate_token():
    try:
        response = requests.post(URL)
        return response.status_code, response.json()
    except Exception as e:
        return "ERROR", str(e)


with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(executor.map(
        lambda _: generate_token(),
        range(5)
    ))

for result in results:
    print(result)