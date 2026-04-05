from fastapi import FastAPI, HTTPException
import hashlib
import time
from pydantic import BaseModel

app = FastAPI(
    title="FPGA-Accelerated SHA-256 API",
    description="SHA-256 hashing accelerated by AWS F1 FPGA (Xilinx UltraScale+)",
    version="1.0.0"
)

# Request model
class HashRequest(BaseModel):
    data: str

# Response model
class HashResponse(BaseModel):
    input: str
    sha256: str
    latency_ms: float
    accelerated_by: str

@app.get("/")
def root():
    return {
        "message": "FPGA Hash API is running",
        "status": "online",
        "fpga_status": "pending (software mode)"
    }

@app.post("/hash", response_model=HashResponse)
def hardware_hash(payload: HashRequest):
    if not payload.data:
        raise HTTPException(status_code=400, detail="data field cannot be empty")

    data = payload.data.encode()

    # Software placeholder — will be swapped with FPGA PCIe call later
    start = time.perf_counter()
    result = hashlib.sha256(data).hexdigest()
    elapsed = time.perf_counter() - start

    return HashResponse(
        input=payload.data,
        sha256=result,
        latency_ms=round(elapsed * 1000, 4),
        accelerated_by="software (FPGA pending quota approval)"
    )

@app.post("/benchmark")
def benchmark(payload: HashRequest):
    if not payload.data:
        raise HTTPException(status_code=400, detail="data field cannot be empty")

    data = payload.data.encode()
    results = []

    # Run 100 iterations to get a solid average
    for _ in range(100):
        start = time.perf_counter()
        hashlib.sha256(data).hexdigest()
        elapsed = time.perf_counter() - start
        results.append(elapsed * 1000)

    return {
        "input": payload.data,
        "iterations": 100,
        "avg_latency_ms": round(sum(results) / len(results), 4),
        "min_latency_ms": round(min(results), 4),
        "max_latency_ms": round(max(results), 4),
        "note": "Software baseline — FPGA numbers will replace this"
    }