import os
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and print 'Page X of Y' 
    along with running header and footer.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#4B5563")) # Slate grey

        # Don't draw header on page 1 (cover)
        if self._pageNumber > 1:
            # Running Header
            self.drawString(54, 11 * inch - 36, "⚡ DASA Tiny-TPU Roadmap | Completed Systems, Architecture Gaps & Execution Plan")
            self.setStrokeColor(colors.HexColor("#D1D5DB"))
            self.setLineWidth(0.5)
            self.line(54, 11 * inch - 42, 8.5 * inch - 54, 11 * inch - 42)

        # Running Footer
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(8.5 * inch - 54, 30, page_str)
        self.drawString(54, 30, "CONFIDENTIAL & PROPRIETARY | IEEE Edge AI Hackathon 2026 - PYNQ-Z2 Project")
        self.setStrokeColor(colors.HexColor("#D1D5DB"))
        self.setLineWidth(0.5)
        self.line(54, 42, 8.5 * inch - 54, 42)

        self.restoreState()


def build_pdf(filename="Tiny_TPU_Architecture_Roadmap.pdf"):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom styles
    primary_color = colors.HexColor("#1E3A8A")   # Deep navy blue
    secondary_color = colors.HexColor("#0D9488") # Teal / cyan
    dark_neutral = colors.HexColor("#1F2937")    # Charcoal body text
    card_bg = colors.HexColor("#F8FAFC")         # Very light slate

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=primary_color,
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=18,
        textColor=primary_color,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        textColor=secondary_color,
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    )

    h3_style = ParagraphStyle(
        'Heading3_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#374151"),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=dark_neutral,
        spaceAfter=6
    )

    body_bold = ParagraphStyle(
        'Body_Bold',
        parent=body_style,
        fontName='Helvetica-Bold'
    )

    bullet_style = ParagraphStyle(
        'Bullet_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=dark_neutral,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=4
    )

    code_style = ParagraphStyle(
        'Code_Custom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1E293B"),
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=6,
        spaceAfter=6
    )

    table_header = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
        alignment=1 # Center
    )

    table_cell = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=dark_neutral
    )

    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=table_cell,
        fontName='Helvetica-Bold'
    )

    story = []

    # ================= COVER / TITLE BLOCK =================
    story.append(Paragraph("⚡ DASA to Tiny-TPU Evolution Roadmap", title_style))
    story.append(Paragraph(
        "<b>Transforming the Adaptive 2D Systolic Array into a Complete Edge Tensor Processing Unit SoC</b><br/>"
        "<i>Comprehensive Audit: What is Completed, Architecture Gaps, Implementation Guide & Resume Uplift</i>",
        subtitle_style
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=primary_color, spaceAfter=14))

    # Meta Info Table
    meta_data = [
        [
            Paragraph("<b>Target FPGA:</b> AMD Xilinx Zynq XC7Z020 (PYNQ-Z2)", table_cell),
            Paragraph("<b>Current Peak Throughput:</b> 102.4 GOPS @ 100 MHz", table_cell),
            Paragraph("<b>Total Power:</b> 0.735 W (65.7% Reduced)", table_cell)
        ],
        [
            Paragraph("<b>Architecture:</b> Dual 16×16 Spatial Meshes (512 MACs)", table_cell),
            Paragraph("<b>DSP Headroom:</b> 128 / 220 Used (92 Slices Free!)", table_cell),
            Paragraph("<b>Target Role:</b> Edge AI & Silicon HW Engineering", table_cell)
        ]
    ]
    t_meta = Table(meta_data, colWidths=[2.5 * inch, 2.5 * inch, 2.5 * inch])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#BFDBFE")),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 14))

    # ================= SECTION 1: EXECUTIVE SUMMARY =================
    story.append(Paragraph("1. Executive Summary & Project Vision", h1_style))
    story.append(Paragraph(
        "The <b>Adaptive 2D Systolic Array Matrix Accelerator (DASA)</b> developed for the IEEE Edge AI Hackathon 2026 "
        "is an exceptionally strong, timing-closed, power-optimized FPGA implementation. It features dual 16×16 compute meshes "
        "(512 concurrent INT8 MACs), dynamic tail tiling, hybrid DSP/LUT mapping (128 DSPs used, leaving 92 DSP slices free), "
        "and runs at 100 MHz with clean timing slack (+1.638 ns WNS) at an ultra-low 0.735 W.",
        body_style
    ))
    story.append(Paragraph(
        "<b>The Opportunity:</b> Right now, the design operates as a high-performance <i>raw matrix multiplication accelerator</i>. "
        "However, in industry and research (Google TPU, Apple Neural Engine, AMD XDNA), matrix accelerators become <b>Tensor Processing Units (TPUs)</b> "
        "when they incorporate on-chip activation pipelines, autonomous command decoders, and direct multi-layer execution capability. "
        "By implementing the remaining ~30% of the TPU pipeline on the unused 92 DSP slices and BRAMs, this project transitions into a "
        "standout <b>custom Silicon/SoC architecture</b> on your resume.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # ================= SECTION 2: WHAT IS COMPLETED (70%) =================
    story.append(Paragraph("2. What Is Already Completed (The 70% Foundation)", h1_style))
    story.append(Paragraph(
        "The existing codebase provides a fully verified, production-grade systolic core. The following systems are complete and tested:",
        body_style
    ))

    completed_features = [
        ("Dual 16×16 Spatial Processing Mesh", "Two independent 256-PE systolic engines (512 MAC lanes total) executing signed INT8 multiplication with 20-bit non-overflow accumulation and triangular wave-front skew registers."),
        ("Hybrid DSP/LUT PE Allocation", "Carefully partitioned to 64 DSP48E1 slices + 192 carry-chain LUT MACs per engine (128/220 DSPs used = 58.18% utilization), freeing 92 DSP slices (41.8% headroom) for PL extensions."),
        ("Power & Operand Data Gating", "Local clock and operand clamping (a_q, b_q clamped to zero when inactive) slashing total on-chip power from 2.145 W down to 0.735 W (-65.7% power reduction, 124.56 GOPS/W)."),
        ("Dynamic Tail Tiling & Active Masking", "Hardware tail masking handles matrix dimensions up to 16×16 with zero padding cycles and zero pipeline bubbles; host software transparently tiles larger matrices."),
        ("Memory & DMA Subsystem", "Ping-Pong True Dual-Port BRAM (Bank 0 / Bank 1) feeding compute engines concurrently with AXI4-Stream MM2S / S2MM transfers over AXI HP0 at burst length 16."),
        ("Comprehensive Hardware Verification", "10 out of 10 SystemVerilog testbench suites passing bit-exact against double-precision NumPy reference models, covering PE units, skew buffers, and dual-engine integration."),
        ("End-to-End Application & Visualization", "Real-time edge vision demo using HandNet INT8 with MediaPipe hand tracking, plus an interactive 3D Three.js systolic wave-front visualizer with live PYNQ bridge.")
    ]

    done_table_data = [[Paragraph("Completed Subsystem", table_header), Paragraph("Architecture & Implementation Details", table_header)]]
    for feat, desc in completed_features:
        done_table_data.append([
            Paragraph(f"<b>✔ {feat}</b>", table_cell_bold),
            Paragraph(desc, table_cell)
        ])

    t_done = Table(done_table_data, colWidths=[2.3 * inch, 5.2 * inch])
    t_done.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), primary_color),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t_done)
    story.append(Spacer(1, 14))

    # ================= SECTION 3: WHAT IS MISSING (30%) =================
    story.append(Paragraph("3. What Is Missing (The 30% Gap to a Full TPU)", h1_style))
    story.append(Paragraph(
        "To elevate the matrix accelerator into a full-fledged <b>Edge Tiny-TPU</b>, four architectural gaps must be addressed:",
        body_style
    ))

    gaps = [
        ("Gap 1: Fused Post-Processing & Activation Unit",
         "CRITICAL (Hardware)",
         "Currently, the PL streams raw INT32 results back to DDR3. The ARM Cortex-A9 host CPU must read all 32-bit words, add channel biases, calculate ReLU/GELU, and perform fixed-point scale/shift back to INT8 in software before the next layer. This causes a <b>4× DRAM bandwidth penalty</b> and stalls the pipeline between layers."),

        ("Gap 2: Autonomous Multi-Tile Command Sequencer",
         "HIGH (Architecture)",
         "For matrix dimensions > 16×16, the ARM CPU manually configures every individual AXI DMA tile burst and polls status flags over AXI-Lite. An on-chip CISC sequencer / command queue is missing that could autonomously loop through tiles without CPU interrupts."),

        ("Gap 3: Standard ONNX / PyTorch Deployment Toolchain",
         "HIGH (Software)",
         "The software stack currently relies on custom Python scripts tailored specifically for the HandNet demonstration. It lacks an automated ONNX runtime parser that can import any standard neural network (e.g. Tiny-YOLO, MobileNet) and schedule its layers onto the FPGA automatically."),

        ("Gap 4: Dynamic Zero-Sparsity Operand Gating",
         "MEDIUM (Power/Optimization)",
         "In ReLU-activated neural networks, 40% to 70% of intermediate feature map activations are exact zeros. While inactive PEs are gated, active PEs still perform multiplications on incoming zeros (0 × W = 0), consuming unnecessary dynamic switching power.")
    ]

    gap_table_data = [[
        Paragraph("Missing Component", table_header),
        Paragraph("Severity & Level", table_header),
        Paragraph("Impact on Performance & Resume", table_header)
    ]]
    for title, sev, imp in gaps:
        gap_table_data.append([
            Paragraph(f"<b>❌ {title}</b>", table_cell_bold),
            Paragraph(f"<b>{sev}</b>", table_cell),
            Paragraph(imp, table_cell)
        ])

    t_gap = Table(gap_table_data, colWidths=[2.2 * inch, 1.4 * inch, 3.9 * inch])
    t_gap.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#DC2626")), # Red header
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t_gap)
    story.append(Spacer(1, 14))

    # Page break for detailed process guide
    story.append(PageBreak())

    # ================= SECTION 4: STEP-BY-STEP PROCESS =================
    story.append(Paragraph("4. Step-by-Step Implementation Guide for Missing Components", h1_style))
    story.append(Paragraph(
        "Here is the exact engineering process to build, verify, and integrate the missing modules to complete the Tiny-TPU.",
        body_style
    ))

    # Phase 1
    story.append(Paragraph("Phase 1: Designing the Fused Post-Processing Datapath (Hardware RTL)", h2_style))
    story.append(Paragraph(
        "<b>Module Name:</b> <code>tpu_activation_unit.sv</code><br/>"
        "<b>Location in Hierarchy:</b> Inserted between <code>c_buf.sv</code> (accumulator capture) and <code>axis_out_adapter.sv</code> (AXI-Stream S2MM).<br/>"
        "<b>Mathematical Formula Implemented:</b>",
        body_style
    ))
    story.append(Paragraph(
        "$$Y_{int8} = \\text{clip}\\left( \\left\\lfloor \\frac{(\\text{ReLU}(C_{int32} + \\text{Bias})) \\times M_0}{2^n} \\right\\rfloor, -128, 127 \\right)$$",
        code_style
    ))
    story.append(Paragraph(
        "<b>4-Stage Pipelined Datapath Architecture:</b>",
        body_bold
    ))
    story.append(Paragraph(
        "• <b>Stage 1 (Bias Addition):</b> Signed 32-bit addition of channel bias. Bias vector is pre-loaded into a lightweight dual-port BRAM buffer during layer setup.<br/>"
        "• <b>Stage 2 (Activation Function):</b> Programmable activation mode selectable via register:<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;- <code>MODE_PASSTHROUGH</code>: Raw linear accumulation.<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;- <code>MODE_RELU</code>: <code>Y = (X < 0) ? 32'd0 : X</code> (single-cycle multiplexer).<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;- <code>MODE_LEAKY_RELU</code>: <code>Y = (X < 0) ? (X >>> 3) : X</code> (arithmetic shift by 0.125 slope).<br/>"
        "• <b>Stage 3 (Fixed-Point Re-quantization Multiplier):</b> Multiplies the 32-bit activated value by a 16-bit quantized scale multiplier ($M_0$) using one DSP slice per streaming lane, followed by a dynamic right-shift by $n$ bits.<br/>"
        "• <b>Stage 4 (Saturating Truncation & Packing):</b> Clamps output to $[-128, +127]$ and packs four 8-bit values into each 32-bit AXI-Stream beat.",
        bullet_style
    ))
    story.append(Paragraph(
        "<b>Hardware Resource Allocation:</b> Only requires <b>4 to 8 DSP slices</b> (out of the 92 free DSPs) and less than 350 LUTs, retaining over 84 spare DSPs for system logic.",
        body_style
    ))
    story.append(Spacer(1, 8))

    # Phase 2
    story.append(Paragraph("Phase 2: Tiny-TPU Command Controller & Autonomous Sequencer", h2_style))
    story.append(Paragraph(
        "<b>Module Name:</b> <code>tpu_sequencer.sv</code><br/>"
        "To decouple the host CPU from micro-managing individual 16×16 tiles, we implement a lightweight hardware state machine that consumes a compact <b>TPU Layer Descriptor</b>:",
        body_style
    ))
    story.append(Paragraph(
        "typedef struct packed {\n"
        "    logic [31:0] dram_base_a;    // DDR3 physical address for input tensor A\n"
        "    logic [31:0] dram_base_b;    // DDR3 physical address for weight tensor B\n"
        "    logic [31:0] dram_base_c;    // DDR3 destination address for result tensor C\n"
        "    logic [15:0] dim_m, dim_k, dim_n; // Full matrix dimensions (e.g. 128, 256, 128)\n"
        "    logic [15:0] quant_mult;     // Fixed-point scale multiplier M0\n"
        "    logic [7:0]  quant_shift;    // Right shift exponent n\n"
        "    logic [1:0]  act_type;       // 00=None, 01=ReLU, 10=LeakyReLU\n"
        "    logic        enable_bias;    // Bias enable flag\n"
        "} tpu_layer_descriptor_t;",
        code_style
    ))
    story.append(Paragraph(
        "<b>Sequencer Execution Loop:</b><br/>"
        "1. Host CPU writes the descriptor to AXI-Lite registers and asserts <code>TPU_START</code>.<br/>"
        "2. Hardware Sequencer calculates tile counts: $N_{tiles} = \\lceil M/16 \\rceil \\times \\lceil N/16 \\rceil \\times \\lceil K/16 \\rceil$.<br/>"
        "3. Sequencer iterates through 3-nested loops ($ti, tj, tk$), managing Ping-Pong BRAM swapping and triggering AXI DMA bursts.<br/>"
        "4. Activates <code>tpu_activation_unit.sv</code> on completion of the inner $K$-loop.<br/>"
        "5. Asserts a single <code>TPU_LAYER_DONE</code> interrupt to the ARM processor only when the entire multi-tile layer finishes.",
        bullet_style
    ))
    story.append(Spacer(1, 8))

    # Phase 3
    story.append(Paragraph("Phase 3: Automated ONNX / PyTorch Deployment Runtime", h2_style))
    story.append(Paragraph(
        "<b>Script Name:</b> <code>onnx_to_tpu.py</code><br/>"
        "Enables standard, industry-compliant neural network execution on the PYNQ-Z2 board:",
        body_style
    ))
    story.append(Paragraph(
        "• <b>Step 1 (Model Ingestion):</b> Loads any standard <code>.onnx</code> model file using ONNX / ONNX-Runtime Python APIs.<br/>"
        "• <b>Step 2 (Graph Parser & Fusion):</b> Scans the computation graph to fuse <code>Conv2D + Add(Bias) + Relu</code> and <code>MatMul + Add + Relu</code> patterns into single TPU operations.<br/>"
        "• <b>Step 3 (INT8 Calibration & Quantization):</b> Extracts FP32 weight tensors, runs symmetric min-max quantization to signed INT8, and calculates the fixed-point scaling factor $M_0$ and shift $n$.<br/>"
        "• <b>Step 4 (Descriptor Generation & Execution):</b> Flattens multi-dimensional tensors using optimized <code>im2col</code>, sends the single layer descriptor to the PYNQ FPGA driver, and retrieves the INT8 feature map in one call.",
        bullet_style
    ))
    story.append(Spacer(1, 10))

    # ================= SECTION 5: RESUME COMPARISON =================
    story.append(Paragraph("5. Resume Impact: Before vs. After Tiny-TPU Transformation", h1_style))
    story.append(Paragraph(
        "Here is how this progression upgrades your resume from a student course project to an advanced silicon/SoC engineering portfolio piece:",
        body_style
    ))

    resume_table = [
        [
            Paragraph("Resume Aspect", table_header),
            Paragraph("Current Project Status", table_header),
            Paragraph("After Tiny-TPU Upgrade", table_header)
        ],
        [
            Paragraph("<b>Project Title</b>", table_cell_bold),
            Paragraph("Adaptive 2D Systolic Array Matrix Multiplier", table_cell),
            Paragraph("<b>Edge Tiny-TPU: Custom AI Accelerator SoC with Fused Activation & Autonomous Sequencer</b>", table_cell_bold)
        ],
        [
            Paragraph("<b>Core Achievement</b>", table_cell_bold),
            Paragraph("Accelerates INT8 matrix multiplication on FPGA with dual 16×16 systolic mesh.", table_cell),
            Paragraph("<b>Engineered an end-to-end Edge Tensor Processor with on-chip fused post-processing (Bias+ReLU+Requant) and autonomous multi-tile layer scheduling.</b>", table_cell)
        ],
        [
            Paragraph("<b>Memory Architecture</b>", table_cell_bold),
            Paragraph("Streams INT32 over DMA to DDR3; CPU performs requantization in software.", table_cell),
            Paragraph("<b>Integrated pipelined fused requantization, cutting DRAM write traffic by 75% (4×) and enabling back-to-back zero-CPU layer chaining.</b>", table_cell)
        ],
        [
            Paragraph("<b>Host Interaction</b>", table_cell_bold),
            Paragraph("ARM CPU manually manages every 16×16 tile transfer over AXI DMA.", table_cell),
            Paragraph("<b>Designed a CISC descriptor engine that executes arbitrary-dimension neural network layers autonomously with a single host dispatch.</b>", table_cell)
        ],
        [
            Paragraph("<b>Demonstrated Workloads</b>", table_cell_bold),
            Paragraph("HandNet INT8 custom CNN demo.", table_cell),
            Paragraph("<b>Automated ONNX compiler running Tiny-YOLOv8 Edge Object Detection and ViT Attention projection blocks.</b>", table_cell)
        ],
        [
            Paragraph("<b>Target Roles</b>", table_cell_bold),
            Paragraph("Entry-level FPGA / Digital Logic", table_cell),
            Paragraph("<b>ASIC/FPGA Design Engineer, AI Hardware Architect, Embedded Silicon Engineer (NVIDIA, AMD, Apple, Qualcomm)</b>", table_cell_bold)
        ]
    ]

    t_res = Table(resume_table, colWidths=[1.5 * inch, 2.9 * inch, 3.1 * inch])
    t_res.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), primary_color),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, card_bg]),
    ]))
    story.append(t_res)
    story.append(Spacer(1, 14))

    # ================= SECTION 6: IMMEDIATE ACTION PLAN =================
    story.append(Paragraph("6. Recommended Immediate Action", h1_style))
    story.append(Paragraph(
        "To begin this upgrade immediately, the logical first milestone is: <br/>"
        "<b>Phase 1 Implementation:</b> Create <code>tpu_activation_unit.sv</code> and its self-checking verification testbench <code>tb_tpu_activation_unit.sv</code> in the repository. "
        "This establishes the fused datapath, verifies mathematical bit-exactness against signed INT8 quantization in Python, and prepares the design for full AXI-Stream integration.",
        body_style
    ))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"[SUCCESS] Generated professional report: {filename}")

if __name__ == "__main__":
    out_pdf = "Tiny_TPU_Architecture_Roadmap.pdf"
    if len(sys.argv) > 1:
        out_pdf = sys.argv[1]
    build_pdf(out_pdf)
