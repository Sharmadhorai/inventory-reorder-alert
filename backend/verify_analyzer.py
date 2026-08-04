#!/usr/bin/env python3
"""
Verification script for stock_analyzer.py
"""

import io
from stock_analyzer import analyze_stock, format_text_report, format_csv_report

def run_tests():
    print("Running Stock Analyzer verification tests...\n")
    
    # Test 1: Simple valid stock
    valid_csv = """item name,current quantity,reorder threshold
Hammer,5,10
Screws (Box),150,50
Safety Goggles,0,15
"""
    result = analyze_stock(io.StringIO(valid_csv))
    assert result["status"] == "success"
    assert len(result["items"]) == 3
    assert result["summary"]["total_items"] == 3
    assert result["summary"]["needs_restock_count"] == 2 # Hammer (5<=10) and Safety Goggles (0<=15)
    assert result["summary"]["out_of_stock_count"] == 1 # Safety Goggles (0)
    assert result["summary"]["low_stock_count"] == 1 # Hammer
    assert result["summary"]["healthy_count"] == 1 # Screws
    
    # Test Priority and Reorder values
    hammer = next(i for i in result["items"] if i["name"] == "Hammer")
    assert hammer["priority_level"] == "Low" # 5/10 = 50% (>=25%)
    assert hammer["suggested_reorder"] == 15 # (10 * 2) - 5
    
    goggles = next(i for i in result["items"] if i["name"] == "Safety Goggles")
    assert goggles["priority_level"] == "Critical" # qty <= 0
    assert goggles["suggested_reorder"] == 30 # (15 * 2) - 0
    
    screws = next(i for i in result["items"] if i["name"] == "Screws (Box)")
    assert screws["priority_level"] == "None"
    assert screws["suggested_reorder"] == 0
    
    print("[PASS] Test 1: Simple valid stock and priority/reorder calculations processed correctly.")
    
    # Test 2: Missing fields & Non-numeric fields (robustness check)
    malformed_csv = """item name,current quantity,reorder threshold
Drill Bits,,8
Measuring Tape,ten,5
,12,10
Paint Brush,25,high
Level,2.5,5.0
Work Gloves,8,8
"""
    result = analyze_stock(io.StringIO(malformed_csv))
    assert result["status"] == "success"
    assert len(result["items"]) == 6
    
    # Row 2: Drill Bits,,8 -> qty coerced to 0.0, threshold 8.0. Needs restock. Row status = Out of Stock (0 <= 0)
    drill_bits = next(i for i in result["items"] if "Drill Bits" in i["name"])
    assert drill_bits["quantity"] == 0
    assert drill_bits["threshold"] == 8
    assert drill_bits["needs_restock"] is True
    assert drill_bits["status"] == "Out of Stock"
    
    # Row 3: Measuring Tape,ten,5 -> qty coerced to 0.0, threshold 5.0. Needs restock. Status = Out of stock.
    measuring_tape = next(i for i in result["items"] if "Measuring Tape" in i["name"])
    assert measuring_tape["quantity"] == 0
    assert measuring_tape["status"] == "Out of Stock"
    
    # Row 4: ,12,10 -> item name coerced to [Unnamed Item at Row 4], qty 12, threshold 10. No restock. Status = Healthy.
    unnamed = next(i for i in result["items"] if "Unnamed Item" in i["name"])
    assert unnamed["quantity"] == 12
    assert unnamed["threshold"] == 10
    assert unnamed["needs_restock"] is False
    assert unnamed["status"] == "Healthy"
    
    # Row 5: Paint Brush,25,high -> qty 25, threshold coerced to 0.0. No restock. Status = Healthy.
    paint_brush = next(i for i in result["items"] if "Paint Brush" in i["name"])
    assert paint_brush["quantity"] == 25
    assert paint_brush["threshold"] == 0
    assert paint_brush["needs_restock"] is False
    assert paint_brush["status"] == "Healthy"

    # Row 6: Level,2.5,5.0 -> float parsing. Needs restock. Status = Low Stock
    level = next(i for i in result["items"] if "Level" in i["name"])
    assert level["quantity"] == 2.5
    assert level["threshold"] == 5.0
    assert level["status"] == "Low Stock"
    
    # Row 7: Work Gloves,8,8 -> equal to threshold. Needs restock. Status = Low Stock
    gloves = next(i for i in result["items"] if "Work Gloves" in i["name"])
    assert gloves["quantity"] == 8
    assert gloves["threshold"] == 8
    assert gloves["needs_restock"] is True
    assert gloves["status"] == "Low Stock"
    
    # Warnings count
    assert len(result["warnings"]) > 0
    print(f"[PASS] Test 2: Robust edge-case resilience verified. Warnings caught: {len(result['warnings'])}")

    # Test 3: Empty CSV check
    empty_csv = ""
    result = analyze_stock(io.StringIO(empty_csv))
    assert result["status"] == "error"
    assert "empty" in result["error"].lower()
    print("[PASS] Test 3: Empty CSV handler works.")

    # Test 4: Missing headers check
    bad_headers_csv = """some header,another header
1,2
"""
    result = analyze_stock(io.StringIO(bad_headers_csv))
    assert result["status"] == "error"
    assert "headers" in result["error"].lower()
    print("[PASS] Test 4: Invalid headers detection works.")
    
    # Test 5: Report rendering tests
    test_report_csv = """item name,current quantity,reorder threshold
Hammer,5,10
Screws (Box),150,50
"""
    analysis = analyze_stock(io.StringIO(test_report_csv))
    text_report = format_text_report(analysis)
    assert "WAREHOUSE RESTOCK REPORT" in text_report
    assert "Hammer" in text_report
    assert "Screws" not in text_report # Screws is healthy, shouldn't show in needing restock list
    
    csv_report = format_csv_report(analysis)
    assert "Suggested Restock Quantity" in csv_report
    assert "Hammer,5,10" in csv_report
    print("[PASS] Test 5: Report formatting works correctly.")
    
    print("\nAll verification tests passed successfully!")

if __name__ == "__main__":
    run_tests()
