from typing import Optional

from ..core.constants import ANGLE_DISPLAY, Angle


def export_to_excel(
    optimizer,
    filename: str = "sst_solution.xlsx",
    scenario_description: Optional[list] = None,
) -> bool:
    """
    Export the solution to a color-coded Excel file for visualization.
    
    Color Coding (Industry Standard):
    - 0°   = GREEN   (fiber direction along load path)
    - 90°  = BLUE    (transverse fibers)
    - +45° = YELLOW  (positive shear)
    - -45° = RED     (negative shear)  
    - DROP = GRAY    (ply dropped)

    Args:
        optimizer: CompositeOptimizer instance with a solved solution.
        filename: Destination Excel filename.
        scenario_description: Optional list of strings describing the scenario
                              expectations to embed in a dedicated sheet.
    """
    if optimizer.solution_matrix is None:
        print("❌ Error: No solution available to export. Run solve() first.")
        return False
    
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        print("❌ Error: openpyxl package required for Excel export.")
        return False
    
    COLORS = {
        Angle.DEG_0:   PatternFill(start_color="90EE90", end_color="90EE90", fill_type="solid"),
        Angle.DEG_90:  PatternFill(start_color="87CEEB", end_color="87CEEB", fill_type="solid"),
        Angle.DEG_45:  PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid"),
        Angle.DEG_M45: PatternFill(start_color="FF9999", end_color="FF9999", fill_type="solid"),
        Angle.DROP:    PatternFill(start_color="808080", end_color="808080", fill_type="solid"),
    }
    
    wb = Workbook()
    ws = wb.active
    ws.title = "SST Solution"
    
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    center_align = Alignment(horizontal='center', vertical='center')
    
    # Header Row
    ws.cell(row=1, column=1, value="Ply Index")
    ws.cell(row=1, column=1).fill = header_fill
    ws.cell(row=1, column=1).font = header_font
    ws.cell(row=1, column=1).alignment = center_align
    ws.cell(row=1, column=1).border = thin_border
    
    for p in range(optimizer.n_panels):
        col = p + 2
        cell = ws.cell(row=1, column=col, value=f"Panel {p}\n(t={optimizer.panel_thicknesses[p]})")
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = thin_border
    
    # Data Rows
    for i in range(optimizer.max_plies):
        row = i + 2
        
        idx_cell = ws.cell(row=row, column=1, value=f"Ply {i}")
        idx_cell.fill = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
        idx_cell.alignment = center_align
        idx_cell.border = thin_border
        
        for p in range(optimizer.n_panels):
            col = p + 2
            angle_code = optimizer.solution_matrix[p, i]
            display_value = ANGLE_DISPLAY.get(angle_code, '?')
            
            cell = ws.cell(row=row, column=col, value=display_value)
            cell.fill = COLORS.get(angle_code, PatternFill())
            cell.alignment = center_align
            cell.border = thin_border
            
            if angle_code == Angle.DROP:
                cell.font = Font(color="FFFFFF", bold=True)
    
    # Column widths
    ws.column_dimensions['A'].width = 12
    for p in range(optimizer.n_panels):
        col_letter = get_column_letter(p + 2)
        ws.column_dimensions[col_letter].width = 15

    # Scenario info sheet for human review
    ws_info = wb.create_sheet(title="Scenario Info")
    title_cell = ws_info.cell(row=1, column=1, value="SCENARIO EXPECTATIONS")
    title_cell.font = Font(bold=True)
    title_cell.alignment = center_align
    ws_info.column_dimensions['A'].width = 100

    if not scenario_description:
        scenario_description = ["No scenario description provided."]

    for idx, line in enumerate(scenario_description, start=2):
        info_cell = ws_info.cell(row=idx, column=1, value=line)
        info_cell.alignment = Alignment(wrap_text=True, vertical='top')
    
    # Legend Sheet
    ws_legend = wb.create_sheet(title="Legend")
    ws_legend.cell(row=1, column=1, value="Angle").font = Font(bold=True)
    ws_legend.cell(row=1, column=2, value="Color").font = Font(bold=True)
    ws_legend.cell(row=1, column=3, value="Description").font = Font(bold=True)
    
    legend_data = [
        (Angle.DEG_0, "0°", "Green", "Longitudinal fibers (load direction)"),
        (Angle.DEG_90, "90°", "Blue", "Transverse fibers"),
        (Angle.DEG_45, "+45°", "Yellow", "Positive shear"),
        (Angle.DEG_M45, "-45°", "Red", "Negative shear"),
        (Angle.DROP, "DROP", "Gray", "Ply dropped (not present)"),
    ]
    
    for idx, (angle_code, angle_name, color_name, description) in enumerate(legend_data, start=2):
        ws_legend.cell(row=idx, column=1, value=angle_name)
        color_cell = ws_legend.cell(row=idx, column=2, value=color_name)
        color_cell.fill = COLORS.get(angle_code, PatternFill())
        if angle_code == Angle.DROP:
            color_cell.font = Font(color="FFFFFF")
        ws_legend.cell(row=idx, column=3, value=description)
    
    # Statistics Sheet
    ws_stats = wb.create_sheet(title="Statistics")
    stats = optimizer.get_angle_statistics()
    
    headers = ["Panel", "Thickness", "0°", "+45°", "-45°", "90°", "DROP", "Strategy"]
    for col, header in enumerate(headers, start=1):
        cell = ws_stats.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
    
    for p in range(optimizer.n_panels):
        row = p + 2
        ws_stats.cell(row=row, column=1, value=f"Panel {p}").alignment = center_align
        ws_stats.cell(row=row, column=2, value=optimizer.panel_thicknesses[p]).alignment = center_align
        ws_stats.cell(row=row, column=3, value=stats[p]['0°']).alignment = center_align
        ws_stats.cell(row=row, column=4, value=stats[p]['+45°']).alignment = center_align
        ws_stats.cell(row=row, column=5, value=stats[p]['-45°']).alignment = center_align
        ws_stats.cell(row=row, column=6, value=stats[p]['90°']).alignment = center_align
        ws_stats.cell(row=row, column=7, value=stats[p]['DROP']).alignment = center_align
        if p == 0:
            ws_stats.cell(row=row, column=8, value=optimizer.strategy.name).alignment = center_align
    
    # Drop Analysis Sheet
    ws_drops = wb.create_sheet(title="Drop Analysis")
    ws_drops.cell(row=1, column=1, value="Transition").font = Font(bold=True)
    ws_drops.cell(row=1, column=2, value="Dropped Indices").font = Font(bold=True)
    ws_drops.cell(row=1, column=3, value="Dropped Angles").font = Font(bold=True)
    
    for p in range(1, optimizer.n_panels):
        row = p + 1
        ws_drops.cell(row=row, column=1, value=f"Panel {p-1} → {p}")
        
        drop_indices = optimizer.get_drop_indices(p)
        ws_drops.cell(row=row, column=2, value=str(drop_indices))
        
        dropped_angles = optimizer.get_dropped_angles(p)
        angle_str = ", ".join([f"{i}:{ANGLE_DISPLAY[a]}" for i, a in dropped_angles.items()])
        ws_drops.cell(row=row, column=3, value=angle_str)
    
    try:
        wb.save(filename)
        print(f"✅ Excel export successful: {filename}")
        print(f"   📊 Sheets: 'SST Solution', 'Scenario Info', 'Legend', 'Statistics', 'Drop Analysis'")
        return True
    except Exception as e:
        print(f"❌ Error saving Excel file: {e}")
        return False
