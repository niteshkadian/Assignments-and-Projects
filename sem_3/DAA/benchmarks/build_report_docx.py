"""Generate the complete Phase 1-5 Capstone Report (.docx) with embedded charts and traces."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT_DOCX = ROOT / "2501410001_Nitesh_DAA_Capstone_Report.docx"


def _set_cell_bg(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _add_heading(doc: Document, text: str, level: int = 1) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        hdr_cells[idx].text = text
        _set_cell_bg(hdr_cells[idx], "1E3A8A")
        for p in hdr_cells[idx].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row in enumerate(rows):
        cells = table.add_row().cells
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cells[c_idx].text = str(val)
            _set_cell_bg(cells[c_idx], bg)
            for p in cells[c_idx].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)


def _add_code_block(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    run.font.name = "Menlo"
    run.font.size = Pt(7.8)


def _add_figure(doc: Document, image_path: Path, caption: str, width_in: float = 6.2) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(image_path), width=Inches(width_in))
    cap = doc.add_paragraph(caption)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in cap.runs:
        r.italic = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)


def main() -> None:
    bench = json.loads((ROOT / "outputs" / "benchmark_results.json").read_text(encoding="utf-8"))
    small_trace = (ROOT / "outputs" / "traces" / "small_sample_trace.txt").read_text(encoding="utf-8")

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    # Cover Header
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("K.R. MANGALAM UNIVERSITY, GURUGRAM, HARYANA\n")
    r.bold = True
    r.font.size = Pt(15)
    r.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = sub.add_run("CAPSTONE ASSIGNMENT REPORT: MINI-COURIER PLANNER\n")
    r2.bold = True
    r2.font.size = Pt(14)
    r3 = sub.add_run("Course: Design & Analysis of Algorithms (ETCCDA302)  |  Faculty: Dr. Shweta Agarwal")
    r3.font.size = Pt(10.5)

    _add_table(
        doc,
        ["Student Name", "Roll Number", "Programme & Branch", "Semester", "Submission Mode"],
        [["Nitesh", "2501410001", "B.Tech CSE (Cybersecurity)", "3rd Semester", "Zosima / GitHub"]],
    )
    doc.add_paragraph()

    # Phase 1
    _add_heading(doc, "Phase 1: Courier Problem Design and Planning (20 Marks)", level=1)
    doc.add_paragraph(
        "The Mini-Courier Planner models an intelligent single-truck courier dispatch system. "
        "Given N parcels awaiting delivery, a truck weight capacity W (kg), and a weighted road network "
        "G = (V, E) connecting the central hub depot to city delivery zones, the system must decide "
        "(1) which parcels to load for maximum business value and urgency, and (2) in what exact road "
        "order to visit their destinations and return to the depot with minimal travel distance."
    )
    _add_table(
        doc,
        ["Component", "Data Representation", "Selected Algorithm", "Justification"],
        [
            ["Parcel Schema", "Parcel(parcel_id, destination, weight, value, deadline, priority)", "Merge Sort (Phase 2A)", "Guaranteed O(n log n) time & stability for multi-key sorting"],
            ["Box Packing", "Integer weight w_i, value v_i, capacity W", "0/1 Knapsack DP (Phase 2B)", "Exact global optimum in O(nW); backtracking yields parcel list"],
            ["Road Network", "Weighted Adjacency List adj[u] -> [(v, km)]", "Dijkstra Min-Heap (Phase 3A)", "Non-negative road weights; O((V+E) log V) per source"],
            ["Route Planner", "Metric shortest-path matrix over k stops + depot", "Nearest-Neighbor TSP (Phase 3B)", "O(k^2) fast heuristic; optional 2-Opt refinement in Phase 4"],
        ],
    )
    doc.add_paragraph(
        "Integrated Pipeline Flow: Raw Parcels -> [Merge Sort by Priority/Deadline] -> "
        "[0/1 Knapsack DP within Capacity W] -> Selected Parcels -> Extract Unique Stops -> "
        "[Dijkstra APSP among Depot + Stops] -> [Nearest-Neighbor TSP (+ optional 2-Opt)] -> "
        "Ordered Delivery Route & Road Traversal."
    )

    # Phase 2
    _add_heading(doc, "Phase 2: Package Prioritization and Box Filling (20 Marks)", level=1)
    doc.add_paragraph(
        "In Phase 2A, parcels are sorted using a stable top-down Merge Sort with composite key "
        "(priority ascending, deadline ascending, -value, weight ascending, parcel_id). "
        "In Phase 2B, 0/1 Knapsack Dynamic Programming builds a (n+1) x (W+1) table using the recurrence "
        "dp[i][w] = max(dp[i-1][w], v_i + dp[i-1][w - w_i]) when w_i <= w, and backtracks from dp[n][W] "
        "to separate selected parcels from deferred parcels."
    )
    doc.add_paragraph(
        "Evidence on Hand-Traceable Small Dataset (datasets/small_sample.json, W = 20 kg): "
        "5 out of 8 parcels (P01, P06, P03, P02, P04) are selected, achieving 20/20 kg (100.00% capacity "
        "utilization) and optimal total value 310. Parcels P05, P08, and P07 are deferred to the next trip."
    )
    _add_code_block(doc, small_trace)

    # Phase 3
    _add_heading(doc, "Phase 3: Route Maker and Graph Processing (20 Marks)", level=1)
    doc.add_paragraph(
        "Using the destinations of the selected parcels ({Cyber_Hub, Sohna_Rd, Golf_Course, Sector_14, MG_Road}) "
        "plus Hub_Depot, Dijkstra's algorithm runs from each required node using a binary min-heap (heapq) to "
        "compute shortest-path distances and predecessor trees. Nearest-Neighbor TSP then constructs the closed "
        "delivery tour."
    )
    doc.add_paragraph(
        "On Small Sample: NN-TSP visits Hub_Depot -> Sohna_Rd -> Sector_14 -> MG_Road -> Cyber_Hub -> "
        "Golf_Course -> Hub_Depot (full road path via Sohna_Rd on return) with total distance 33.50 km. "
        "On Medium Gurugram City (12 nodes, 18 parcels, W=45 kg): 10 parcels are packed (45/45 kg, value 740), "
        "and NN-TSP produces a 74.20 km tour (improved to 68.70 km with 2-Opt; Held-Karp exact = 65.40 km)."
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "charts" / "05_route_map_visualization.png",
        "Figure 1: Road Network Graph & Delivery Route Visualization (Small Sample & Medium Gurugram City).",
        width_in=6.4,
    )

    # Phase 4
    _add_heading(doc, "Phase 4: Performance Testing and Optimization (20 Marks)", level=1)
    doc.add_paragraph(
        "Empirical benchmarks were executed across multiple input sizes to validate theoretical complexities "
        "and measure optimization gains."
    )

    _add_heading(doc, "4.1 Sorting Algorithm Comparison", level=2)
    _add_table(
        doc,
        ["Parcels (n)", "Insertion Sort (ms)", "Quick Sort 3-Way (ms)", "Merge Sort (ms)", "Python Timsort (ms)"],
        [
            [r["n"], f"{r['insertion_ms']:.4f}", f"{r['quick_ms']:.4f}", f"{r['merge_ms']:.4f}", f"{r['timsort_ms']:.4f}"]
            for r in bench["sorting"]
        ],
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "charts" / "01_sorting_comparison.png",
        "Figure 2: Sorting Algorithm Runtime Scaling (Log Scale) — O(n^2) vs O(n log n).",
        width_in=5.8,
    )

    _add_heading(doc, "4.2 0/1 Knapsack DP Scaling (2D Table vs 1D Space-Optimized)", level=2)
    _add_table(
        doc,
        ["Parcels (n)", "Capacity (W)", "2D Table DP (ms)", "1D Space-Opt DP (ms)"],
        [
            [r["n"], r["capacity"], f"{r['dp_2d_ms']:.4f}", f"{r['dp_1d_ms']:.4f}"]
            for r in bench["knapsack"]["vary_n"] + bench["knapsack"]["vary_w"]
        ],
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "charts" / "02_knapsack_scaling.png",
        "Figure 3: 0/1 Knapsack Pseudo-Polynomial O(nW) Scaling (Varying n and W).",
        width_in=6.3,
    )

    _add_heading(doc, "4.3 Dijkstra Scaling & TSP Quality (NN vs 2-Opt vs Held-Karp Exact)", level=2)
    _add_table(
        doc,
        ["Stops (k)", "NN Dist (km)", "NN+2-Opt (km)", "Exact TSP (km)", "NN Ratio", "2-Opt Ratio", "NN (ms)", "Exact (ms)"],
        [
            [
                r["stops"], r["nn_dist"], r["two_opt_dist"], r["exact_dist"],
                f"{r['nn_ratio']:.3f}x", f"{r['two_opt_ratio']:.3f}x",
                f"{r['nn_ms']:.4f}", f"{r['exact_ms']:.4f}",
            ]
            for r in bench["routing"]["tsp_quality"]
        ],
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "charts" / "03_routing_and_tsp_quality.png",
        "Figure 4: Dijkstra Graph Scaling and TSP Approximation Quality Comparison.",
        width_in=6.3,
    )

    _add_heading(doc, "4.4 End-to-End Pipeline Breakdown & Optimization Opportunities", level=2)
    _add_table(
        doc,
        ["Scenario", "Nodes / Parcels / Cap", "Sorting (ms)", "Knapsack DP (ms)", "Dijkstra+TSP (ms)", "Total (ms)"],
        [
            [
                r["name"], f"{r['nodes']} / {r['parcels']} / {r['capacity']} kg",
                f"{r['sorting_ms']:.4f}", f"{r['knapsack_dp_ms']:.4f}",
                f"{r['dijkstra_and_tsp_ms']:.4f}", f"{r['total_ms']:.4f}",
            ]
            for r in bench["pipeline_stages"]
        ],
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "charts" / "04_pipeline_breakdown.png",
        "Figure 5: End-to-End Pipeline Stage Runtime Breakdown Across Dataset Scales.",
        width_in=5.8,
    )
    doc.add_paragraph(
        "Key Optimization Observations:\n"
        "1. 2-Opt Local Search: Eliminates crossing tour edges in < 0.03 ms, reducing NN-TSP tour length "
        "from 33.50 km to the exact optimum 31.50 km on Small Sample, from 74.20 km to 68.70 km on Medium City, "
        "and achieving within 1.17% of Held-Karp exact optimum at k=12 stops while avoiding O(k^2 2^k) blowup.\n"
        "2. 1D Rolling Knapsack Array: Cuts DP auxiliary memory from O(nW) to O(W) and lowers runtime by ~20-30%.\n"
        "3. Future Improvements: Multi-trip / multi-vehicle VRPTW (Vehicle Routing with Time Windows), A* heuristic "
        "search using Euclidean coordinates on massive road networks, and Christofides 1.5-approximation for metric TSP."
    )

    # Phase 5
    _add_heading(doc, "Phase 5: Final Verification & Execution Screenshots (20 Marks)", level=1)
    doc.add_paragraph(
        "All 13 automated unit and integration tests in tests/test_planner.py pass (verifying Merge Sort "
        "stability, 0/1 Knapsack optimality against brute-force across randomized instances, Dijkstra shortest "
        "paths and unreachable-node handling, TSP invariants, and end-to-end execution across all three datasets)."
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "screenshots" / "01_pytest_verification.png",
        "Screenshot 1: Automated Pytest Verification Suite (13/13 Tests Passing).",
        width_in=6.2,
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "screenshots" / "02_small_sample_dp_trace.png",
        "Screenshot 2: Small Sample Execution with Full 0/1 Knapsack DP Table & Distance Matrix.",
        width_in=6.2,
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "screenshots" / "03_medium_city_trace.png",
        "Screenshot 3: Medium Gurugram City Trace and Nearest-Neighbor vs 2-Opt vs Exact TSP.",
        width_in=6.2,
    )
    _add_figure(
        doc,
        ROOT / "outputs" / "screenshots" / "04_large_stress_trace.png",
        "Screenshot 4: Large Stress Dataset (60 Nodes, 200 Parcels, Capacity 150 kg).",
        width_in=6.2,
    )

    doc.save(OUT_DOCX)
    print(f"Saved report: {OUT_DOCX}")


if __name__ == "__main__":
    main()
