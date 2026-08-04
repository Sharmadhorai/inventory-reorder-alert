import os
import sys
import io
from typing import List, Dict, Any
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Add the current directory to python path to resolve local imports
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from stock_analyzer import analyze_stock, format_text_report, format_csv_report

app = FastAPI(title="Warehouse Reorder Analyzer API")

# Define request schemas for custom reports
class ItemData(BaseModel):
    name: str
    quantity: float
    threshold: float
    status: str
    needs_restock: bool
    priority_level: str
    suggested_reorder: float

class ExportRequest(BaseModel):
    items: List[ItemData]
    format: str # 'txt' or 'csv'

@app.post("/api/analyze")
async def analyze_file(file: UploadFile = File(...)):
    """
    Upload a CSV file and return the stock analysis (items list, stats, warnings).
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")
    
    try:
        # Read the file content
        contents = await file.read()
        # Convert bytes to string stream
        string_io = io.StringIO(contents.decode('utf-8'))
        
        # Analyze
        analysis = analyze_stock(string_io)
        
        if analysis["status"] == "error":
            raise HTTPException(status_code=400, detail=analysis["error"])
            
        return analysis
        
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")

@app.post("/api/export-report")
async def export_report(request: ExportRequest):
    """
    Generates and downloads a restock report based on UI data (allows for custom edits).
    """
    # Reconstruct the analysis dict structure expected by stock_analyzer functions
    items_list = []
    warnings = []
    
    for idx, item in enumerate(request.items, start=2):
        items_list.append({
            "row_number": idx,
            "name": item.name,
            "quantity": item.quantity,
            "threshold": item.threshold,
            "needs_restock": item.needs_restock,
            "status": item.status,
            "priority_level": item.priority_level,
            "suggested_reorder": item.suggested_reorder,
            "warnings": []
        })
        
    # Recalculate summary
    total_items = len(items_list)
    needs_restock_count = sum(1 for item in items_list if item["needs_restock"])
    out_of_stock_count = sum(1 for item in items_list if item["status"] == "Out of Stock")
    low_stock_count = needs_restock_count - out_of_stock_count
    healthy_count = total_items - needs_restock_count
    
    analysis = {
        "items": items_list,
        "summary": {
            "total_items": total_items,
            "needs_restock_count": needs_restock_count,
            "out_of_stock_count": out_of_stock_count,
            "low_stock_count": low_stock_count,
            "healthy_count": healthy_count,
            "warehouse_health_score": round((healthy_count / total_items * 100), 1) if total_items > 0 else 100.0
        },
        "warnings": []
    }
    
    if request.format == "csv":
        report_content = format_csv_report(analysis)
        media_type = "text/csv"
        filename = "warehouse_restock_report.csv"
    else:
        report_content = format_text_report(analysis)
        media_type = "text/plain"
        filename = "warehouse_restock_report.txt"
        
    return StreamingResponse(
        io.StringIO(report_content),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.get("/api/sample-csv")
async def get_sample_csv():
    """
    Downloads the pre-defined sample CSV file.
    """
    sample_path = os.path.join(os.path.dirname(current_dir), "sample_data", "stock.csv")
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail="Sample CSV file not found.")
    return FileResponse(
        sample_path, 
        media_type="text/csv", 
        filename="warehouse_sample_stock.csv"
    )

# HTML GUI Serve
# Serve frontend files
frontend_dir = os.path.join(os.path.dirname(current_dir), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def serve_index():
        index_path = os.path.join(frontend_dir, "index.html")
        if os.path.exists(index_path):
            with open(index_path, "r", encoding="utf-8") as f:
                return f.read()
        return "<h3>Index file not found in frontend directory. Run the server after writing index.html</h3>"
else:
    @app.get("/")
    async def root():
        return {"message": "Frontend static directory not found. Please place index.html in the frontend folder."}
