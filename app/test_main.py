from fastapi.testclient import TestClient
import os

os.environ["API_KEY"] = "simple_key"

from main import app

client = TestClient(app)


def test_read_main():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"service": "on"}


def test_extract_name():
    """
    """
    response = client.get("/extract/",
                          json={"text": "Mi chiamo John",
                                "language": "it", "entity_types": ["FIRST_NAME"]},
                          headers={"key": "simple_key"})
    assert response.json()["score"] == "1"
    assert response.json()["FIRSTNAME"] == "John"


def test_extract_datetime():
    """
    """
    response = client.get("/extract/",
                          json={"text": "Mi chiamo John, voglio prenotare il 27 febbraio alle 19 e quarantacinque",
                                "language": "it", "entity_types": ["DATETIME"]},
                          headers={"key": "simple_key"})
    # print(">>>>>>>>>>>> response", response.json(), response.text)
    # {"DATE":"2020-02-27","TIME":"19:45","TIME_RANGE_HOUR":0.25}
    assert response.json().get("FIRSTNAME") is None
    assert response.json()["DATE"] == "2020-02-27"
    assert response.json()["TIME"] == "19:45"
