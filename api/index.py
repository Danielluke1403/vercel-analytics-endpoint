# api/index.py
import os
import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from statistics import mean
from typing import List

app = FastAPI()

# Enable CORS for POST requests from any origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST"],
    allow_headers=["*"],
)

# Define what the incoming JSON should look like
class AnalyticsRequest(BaseModel):
    regions: List[str]
    threshold_ms: int

# Load the telemetry data (you'll upload this to Vercel too)
def load_telemetry_data():
    # In production, you'd load from a URL or database
    # For now, we'll read from a file in the same directory
    with open(os.path.join(os.path.dirname(__file__), '..', 'q-vercel-latency.json'), 'r') as f:
        return json.load(f)

def calculate_p95(data: List[float]) -> float:
    """Calculate 95th percentile"""
    sorted_data = sorted(data)
    index = int(0.95 * len(sorted_data))
    return sorted_data[min(index, len(sorted_data) - 1)]

@app.post("/analytics")
def analyze_latency(request: AnalyticsRequest):
    telemetry = load_telemetry_data()
    
    results = {}
    
    for region in request.regions:
        # Filter data for this region
        region_data = [record for record in telemetry if record.get('region') == region]
        
        if not region_data:
            results[region] = {
                "avg_latency": 0,
                "p95_latency": 0,
                "avg_uptime": 0,
                "breaches": 0
            }
            continue
        
        # Extract latencies and uptimes
        latencies = [record['latency_ms'] for record in region_data if 'latency_ms' in record]
        uptimes = [record['uptime_pct'] for record in region_data if 'uptime_pct' in record]
        
        # Calculate metrics
        avg_latency = mean(latencies) if latencies else 0
        p95_latency = calculate_p95(latencies) if latencies else 0
        avg_uptime = mean(uptimes) if uptimes else 0
        
        # Count breaches (records above threshold)
        breaches = sum(1 for record in region_data 
                      if record.get('latency_ms', 0) > request.threshold_ms)
        
        results[region] = {
            "avg_latency": round(avg_latency, 2),
            "p95_latency": round(p95_latency, 2),
            "avg_uptime": round(avg_uptime, 2),
            "breaches": breaches
        }
    
    return results