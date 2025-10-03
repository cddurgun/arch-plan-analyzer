# 🎨 Dashboard User Guide

## Interactive Architectural Plan Compliance Analyzer

### 🚀 Quick Start

```bash
# Navigate to project directory
cd arch-plan-analyzer

# Start the dashboard
./run_dashboard.sh

# Or manually:
streamlit run dashboard.py
```

**Dashboard URL**: http://localhost:8501

---

## 🎯 Features

### 📤 Step-by-Step Analysis

The dashboard provides an interactive, guided workflow:

1. **📤 PDF Upload**
   - Upload your architectural plan PDF
   - Supports 1/1.000 scale implementation plans
   - Automatic file validation

2. **🤖 AI Analysis Planning**
   - GPT-4 Turbo creates custom analysis plan
   - Identifies key steps based on your PDF
   - Optimizes extraction strategy

3. **🔄 Progressive Analysis**
   - **Step 1**: PDF ingestion and page rendering
   - **Step 2**: Page processing at 800 DPI
   - **Step 3**: Vector and text extraction
   - **Step 4**: Geometry detection (walls, rooms, parcels)
   - **Step 5**: Metrics calculation (FAR, TAKS, setbacks)
   - **Step 6**: Compliance rule checking
   - **Step 7**: Report generation

4. **📊 Real-Time Results**
   - Live violation detection
   - Immediate feedback per step
   - Visual progress indicators

5. **🤖 AI-Powered Insights**
   - Natural language violation explanations
   - Remediation recommendations
   - Ambiguity resolution

6. **📥 Export Reports**
   - JSON (machine-readable)
   - HTML (styled report)
   - PDF (coming soon)

---

## 🖥️ Dashboard Layout

### Main Tabs

#### 1️⃣ Analiz (Analysis)

**Upload Section**:
- Drag-and-drop or click to upload PDF
- File size and format validation
- Upload confirmation

**AI Planning** (auto-generated):
- Custom step-by-step plan
- Optimized for your document
- Powered by GPT-4 Turbo

**Progress Section**:
- Visual progress bar
- Current step indicator
- Step-by-step execution
- "Next Step" or "Complete All" buttons

**Live Results**:
- Metrics display (TAKS, FAR, etc.)
- Violation alerts
- AI explanations (optional)

#### 2️⃣ Sonuçlar (Results)

**Summary Cards**:
- 📄 Total pages
- 🏘️ Parcels detected
- 🏢 Buildings found
- ⚠️ Violations count

**Violations Detail**:
- Color-coded by severity (🔴 High, 🟡 Medium, 🟢 Low)
- Measured vs. required values
- Explanations in Turkish
- AI-generated remediation advice

**Category Breakdown**:
- Residential compliance
- Commercial compliance
- Traditional settlement
- Hotel/Tourism
- Public services

**Downloads**:
- JSON report
- HTML report
- Evidence images (if available)

#### 3️⃣ Hakkında (About)

- System information
- Supported zones
- Building codes reference
- Technology stack

### Sidebar

**⚙️ Settings**:
- **DPI Resolution**: 300-1200 (default: 800)
- **Vector Extraction**: Enable/disable CAD vector parsing
- **Vision Detection**: YOLOv8 for symbols (experimental)
- **OCR**: Text recognition (experimental)

**🤖 AI Agent Status**:
- Connection indicator
- Model name (GPT-4 Turbo)

**📚 Rules Info**:
- Loaded rules count
- Zone types count

**🔄 Reset**:
- Clear all analysis data
- Start fresh session

---

## 📋 Example Workflow

### Scenario: Analyze Development Residential Building

1. **Start Dashboard**
   ```bash
   streamlit run dashboard.py
   ```

2. **Upload PDF**
   - Click "Browse files" or drag PDF
   - Wait for upload confirmation
   - AI generates analysis plan automatically

3. **Review AI Plan** (example):
   ```
   1. Extract CAD vectors from PDF pages
   2. Detect parcel boundaries and zone labels
   3. Identify building footprints
   4. Calculate FAR (Emsal) and TAKS metrics
   5. Check setback requirements (5m front, 3m side)
   6. Verify floor count and height limits
   7. Generate compliance report
   ```

4. **Execute Analysis**
   - Option A: Click "▶️ Sonraki Adım" (Next Step) for each stage
   - Option B: Click "⏩ Tüm Adımları Tamamla" (Complete All)

5. **Review Results** (Step 5 - Metrics):
   ```
   TAKS: 0.455 (Building coverage)
   FAR:  0.909 (Floor area ratio)
   Parcel: 550 m²
   Footprint: 250 m²
   ```

6. **Check Violations** (Step 6):
   ```
   ❌ Found 3 violations:

   🟠 [HIGH] RES-006: Maximum FAR - development residential
      Measured: 0.91 ratio
      Required: ≤ 0.40 ratio
      → FAR limit exceeded. Reduce total floor area or increase parcel size.

   🟠 [HIGH] RES-007: Front setback - development residential
      Measured: 4.00 m
      Required: ≥ 5.00 m
      → Building too close to street. Move back 1.0m.

   🟠 [HIGH] RES-008: Side setback - development residential
      Measured: 2.00 m
      Required: ≥ 3.00 m
      → Side clearance insufficient. Increase by 1.0m.
   ```

7. **Get AI Recommendations**:
   ```
   🤖 AI Önerileri:

   1. Emsal değerini düşürmek için toplam inşaat alanını 220 m²'ye
      (2 kat × 110 m² taban) düşürün. Bu FAR'ı 0.40'a getirir.

   2. Binanı ön bahçe mesafesini 5 metreye çıkarın. Ön cepheyi 1
      metre geriye alın.

   3. Yan bahçe mesafelerini 3 metreye çıkarın. Bina genişliğini
      2 metre daraltın.

   4. Alternatif: Daha büyük bir parsel (min. 625 m²) arayın ki
      mevcut bina ölçüleri uygun olsun.
   ```

8. **Download Report**
   - Switch to "📊 Sonuçlar" tab
   - Click "📥 JSON Rapor İndir" or "📥 HTML Rapor İndir"
   - Review detailed compliance report

---

## 🎨 UI Features

### Visual Indicators

- **Progress Bar**: Real-time step completion
- **Color Coding**:
  - 🔴 Red: High severity violations
  - 🟡 Yellow: Medium severity
  - 🟢 Green: Low severity / Pass
  - 🔵 Blue: Information/Metrics

- **Status Icons**:
  - ✅ Success/Complete
  - ❌ Fail/Violation
  - ⚠️ Warning
  - ℹ️ Information
  - 🤖 AI-generated content

### Interactive Elements

- **Expandable Sections**: Click to show/hide details
- **Step Navigation**: Manual or automatic progression
- **Real-time Updates**: Live metrics as they're calculated
- **Responsive Layout**: Works on desktop and tablet

---

## 🤖 AI Agent Capabilities

The integrated GPT-4 Turbo agent provides:

### 1. Analysis Planning
```
Input: PDF metadata + configuration
Output: Customized step-by-step plan
```

### 2. Violation Explanations
```
Input: Violation data + building metrics
Output: Natural language explanation in Turkish
Example: "Ölçülen emsal değeri (0.91) bölge için izin verilen
maksimum değeri (0.40) aşmaktadır. Toplam inşaat alanını
azaltmanız veya daha büyük bir parsel seçmeniz gerekmektedir."
```

### 3. Remediation Recommendations
```
Input: List of violations + building context
Output: Prioritized action items
- Specific measurements
- Design alternatives
- Cost implications
- Priority ordering
```

### 4. Ambiguity Resolution
```
Input: Uncertain detection + evidence
Output: Best-guess + confidence score + review flag
Example: "Room type uncertain (60% office, 40% residential).
Flagged for manual review."
```

---

## ⚙️ Configuration Options

### Analysis Settings (Sidebar)

| Parameter | Range | Default | Description |
|-----------|-------|---------|-------------|
| **DPI** | 300-1200 | 800 | Rendering resolution |
| **Vector** | On/Off | On | Extract CAD vectors |
| **Vision** | On/Off | Off | YOLOv8 detection |
| **OCR** | On/Off | Off | Text recognition |

### AI Agent Settings (.env)

```env
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-4-turbo-preview
DEFAULT_DPI=800
```

---

## 📊 Supported Metrics

The dashboard calculates and displays:

- **FAR (Emsal)**: Total floor area ÷ Parcel area
- **TAKS**: Building footprint ÷ Parcel area
- **KAKS**: Gross construction area ÷ Parcel area
- **Setbacks**: Front, side (left/right), rear
- **Height**: Building height in meters
- **Floor Count**: Number of stories
- **Parcel Area**: Land area in m²
- **Footprint**: Ground floor area in m²

---

## 🔧 Troubleshooting

### Dashboard won't start

```bash
# Check dependencies
pip3 install streamlit python-dotenv openai

# Verify .env file exists
cat .env

# Run with verbose mode
streamlit run dashboard.py --logger.level=debug
```

### AI Agent not working

```bash
# Check API key
grep OPENAI_API_KEY .env

# Test connection
python3 -c "from openai import OpenAI; print(OpenAI().models.list())"
```

### Upload fails

- Check file is PDF format
- Verify file size < 200MB
- Ensure storage/uploads/ directory exists

### Metrics not calculating

- Verify rule engine loaded (sidebar shows "✅ XX rules loaded")
- Check zone type is recognized
- Review browser console for errors (F12)

---

## 🎯 Tips for Best Results

1. **High-Quality PDFs**
   - Use vector PDFs (from CAD) when possible
   - Minimum 300 DPI for raster PDFs
   - Clear, legible text

2. **Step-by-Step Mode**
   - Use manual stepping for first analysis
   - Review AI explanations at each stage
   - Verify metrics before proceeding

3. **Zone Identification**
   - Ensure PDF includes zone labels (GKA, MKA, etc.)
   - Check legend/plan notes are visible
   - Confirm scale is 1/1.000

4. **Review AI Suggestions**
   - AI recommendations are advisory
   - Verify with professional architect
   - Consider site-specific constraints

---

## 📞 Support

**Issues**: Check console logs (F12 in browser)
**Errors**: Review `logs/` directory
**Questions**: See main README.md

---

## 🎉 Success Example

```
✅ Analysis Complete!

📊 Summary:
   - 1 PDF processed
   - 1 parcel detected (550 m²)
   - 1 building analyzed
   - 3 violations found

⚠️ Violations:
   - FAR exceeded (0.91 > 0.40)
   - Front setback insufficient (4.0m < 5.0m)
   - Side setback insufficient (2.0m < 3.0m)

🤖 AI Recommendations:
   1. Reduce building height to 1 floor
   2. Move building 1m back from street
   3. Narrow building width by 2m

📥 Reports:
   - report_20251003_143025.json
   - report_20251003_143025.html
```

---

**Dashboard Ready!** 🚀

Start analyzing: `streamlit run dashboard.py`
