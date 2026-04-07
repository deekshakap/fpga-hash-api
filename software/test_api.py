import pytest
import hashlib
from fastapi.testclient import TestClient
from api import app

client = TestClient(app)


# ─── Root endpoint ────────────────────────────────────────────────────────────

def test_root_returns_200():
    response = client.get("/")
    assert response.status_code == 200

def test_root_has_status_field():
    response = client.get("/")
    assert "status" in response.json()

def test_root_has_fpga_status():
    response = client.get("/")
    assert "fpga_status" in response.json()


# ─── Hash endpoint ─────────────────────────────────────────────────────────────

def test_hash_hello_world():
    response = client.post("/hash", json={"data": "hello world"})
    assert response.status_code == 200

def test_hash_returns_correct_sha256():
    response = client.post("/hash", json={"data": "hello world"})
    result = response.json()["sha256"]
    expected = hashlib.sha256(b"hello world").hexdigest()
    assert result == expected

def test_hash_returns_input_field():
    response = client.post("/hash", json={"data": "hello world"})
    assert response.json()["input"] == "hello world"

def test_hash_returns_latency():
    response = client.post("/hash", json={"data": "hello world"})
    assert "latency_ms" in response.json()
    assert response.json()["latency_ms"] >= 0

def test_hash_returns_accelerated_by():
    response = client.post("/hash", json={"data": "hello world"})
    assert "accelerated_by" in response.json()

def test_hash_empty_string_returns_400():
    response = client.post("/hash", json={"data": ""})
    assert response.status_code == 400

def test_hash_missing_field_returns_422():
    response = client.post("/hash", json={})
    assert response.status_code == 422

def test_hash_different_inputs_give_different_hashes():
    r1 = client.post("/hash", json={"data": "hello"}).json()["sha256"]
    r2 = client.post("/hash", json={"data": "world"}).json()["sha256"]
    assert r1 != r2

def test_hash_same_input_gives_same_hash():
    r1 = client.post("/hash", json={"data": "consistent"}).json()["sha256"]
    r2 = client.post("/hash", json={"data": "consistent"}).json()["sha256"]
    assert r1 == r2

def test_hash_long_input():
    long_str = "a" * 1000
    response = client.post("/hash", json={"data": long_str})
    assert response.status_code == 200
    assert len(response.json()["sha256"]) == 64


# ─── Benchmark endpoint ────────────────────────────────────────────────────────

def test_benchmark_returns_200():
    response = client.post("/benchmark", json={"data": "hello world"})
    assert response.status_code == 200

def test_benchmark_has_all_fields():
    response = client.post("/benchmark", json={"data": "hello world"})
    data = response.json()
    assert "avg_latency_ms" in data
    assert "min_latency_ms" in data
    assert "max_latency_ms" in data
    assert "iterations" in data

def test_benchmark_min_less_than_max():
    response = client.post("/benchmark", json={"data": "hello world"})
    data = response.json()
    assert data["min_latency_ms"] <= data["max_latency_ms"]

def test_benchmark_runs_100_iterations():
    response = client.post("/benchmark", json={"data": "hello world"})
    assert response.json()["iterations"] == 100

def test_benchmark_empty_string_returns_400():
    response = client.post("/benchmark", json={"data": ""})
    assert response.status_code == 400