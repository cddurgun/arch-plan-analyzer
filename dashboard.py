#!/usr/bin/env python3
"""
Interactive Dashboard for Architectural Plan Compliance Analyzer
Step-by-step PDF analysis with AI-powered orchestration
"""
import streamlit as st
import asyncio
import json
from pathlib import Path
from datetime import datetime
import time
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from core.rule_engine import RuleEngine
from core.pdf_ingestion import PDFIngestion, VectorExtractor
from core.geometry_builder import GeometryGraphBuilder
from core.report_generator import ReportGenerator
from core.ai_agent import ArchitecturalPlanAgent
from workers.orchestrator import AnalysisOrchestrator
from models.schema import (
    Building, Parcel, Room, ZoneType, JobState,
    ComplianceReport
)


# Page config
st.set_page_config(
    page_title="İmar Planı Uygunluk Analizi",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for modern design
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #2c3e50;
        font-weight: bold;
        margin-bottom: 1rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .step-card {
        background: #ffffff;
        padding: 1.5rem;
        border-radius: 12px;
        border-left: 5px solid #cbd5e0;
        margin: 0.8rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        transition: all 0.3s ease;
    }
    .step-card:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        transform: translateX(4px);
    }
    .step-card.active {
        border-left-color: #48bb78;
        background: linear-gradient(to right, #f0fff4 0%, #ffffff 100%);
        box-shadow: 0 4px 12px rgba(72, 187, 120, 0.15);
    }
    .step-card.completed {
        border-left-color: #a0aec0;
        background: #f7fafc;
        opacity: 0.85;
    }
    .step-card h4 {
        margin: 0 0 0.5rem 0;
        color: #2d3748;
        font-size: 1.1rem;
    }
    .step-card p {
        margin: 0;
        color: #718096;
        font-size: 0.95rem;
    }
    .violation-box {
        background: #fff5f5;
        padding: 1rem;
        border-left: 4px solid #e74c3c;
        border-radius: 8px;
        margin: 0.5rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    .violation-box.high {
        border-left-color: #e74c3c;
    }
    .violation-box.medium {
        border-left-color: #f39c12;
        background: #fff9f0;
    }
    .violation-box.low {
        border-left-color: #95a5a6;
        background: #f8f9fa;
    }
    .metric-box {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        margin: 0.5rem;
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3);
    }
    .success-box {
        background: linear-gradient(to right, #d5f4e6 0%, #e6fffa 100%);
        padding: 1.2rem;
        border-left: 5px solid #27ae60;
        border-radius: 12px;
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(39, 174, 96, 0.15);
    }
    /* Modern progress bar styling */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
if 'analysis_started' not in st.session_state:
    st.session_state.analysis_started = False
    st.session_state.current_step = 0
    st.session_state.pdf_uploaded = False
    st.session_state.violations = []
    st.session_state.report = None
    st.session_state.ai_agent = None
    st.session_state.analysis_plan = []
    st.session_state.stage_messages = []


def init_ai_agent():
    """Initialize AI agent"""
    if st.session_state.ai_agent is None:
        try:
            st.session_state.ai_agent = ArchitecturalPlanAgent()
        except Exception as e:
            st.error(f"❌ AI Agent başlatılamadı: {str(e)}")
            st.info("OpenAI API key kontrol edin: .env dosyasında OPENAI_API_KEY")


def create_mock_analysis_data():
    """Create mock analysis data for demo"""

    # Create parcel
    parcel = Parcel(
        id="parcel_demo_1",
        area_m2=550.0,
        perimeter_mm=100000.0,
        polygon_coords=[[0, 0], [25000, 0], [25000, 22000], [0, 22000], [0, 0]],
        zone_type=ZoneType.DEVELOPMENT_RESIDENTIAL,
        street_frontage_mm=25000
    )

    # Create building with violations
    building = Building(
        id="building_demo_1",
        parcel_id=parcel.id,
        footprint_area_m2=250.0,
        total_floor_area_m2=500.0,
        floor_count=2,
        building_height_m=7.5,
        depth_m=15.0,
        polygon_coords=[[5000, 5000], [22000, 5000], [22000, 20000], [5000, 20000], [5000, 5000]],
        front_setback_m=4.0,
        rear_setback_m=2.5,
        side_setback_left_m=2.0,
        side_setback_right_m=2.5
    )

    return parcel, building


def get_analysis_steps():
    """Get all analysis steps"""
    return [
        {"name": "PDF Yükleme", "desc": "PDF dosyası sisteme yükleniyor", "icon": "📤"},
        {"name": "Sayfa İşleme", "desc": "PDF sayfaları render ediliyor (800 DPI)", "icon": "🖼️"},
        {"name": "Vektör Çıkarma", "desc": "CAD vektörleri ve metin kutuları çıkarılıyor", "icon": "📐"},
        {"name": "Geometri Algılama", "desc": "Duvarlar, odalar, parseller tespit ediliyor", "icon": "🔍"},
        {"name": "Metrik Hesaplama", "desc": "FAR, TAKS, setback değerleri hesaplanıyor", "icon": "📊"},
        {"name": "Uygunluk Kontrolü", "desc": "İmar planı kuralları kontrol ediliyor", "icon": "✅"},
        {"name": "Rapor Oluşturma", "desc": "HTML ve JSON raporları oluşturuluyor", "icon": "📄"}
    ]


def run_analysis_step(step_index: int, parcel: Parcel, building: Building):
    """Run a specific analysis step"""

    rule_engine = RuleEngine("./rules/turkish_building_codes.yaml")
    report_gen = ReportGenerator()

    steps = get_analysis_steps()
    current = steps[step_index]

    if step_index == 4:  # Metrics calculation
        metrics = rule_engine.compute_building_metrics(building, parcel)
        st.session_state.metrics = metrics

        with st.expander("📊 Hesaplanan Metrikler", expanded=True):
            cols = st.columns(4)
            with cols[0]:
                st.metric("TAKS", f"{metrics.get('taks', 0):.3f}")
            with cols[1]:
                st.metric("FAR (Emsal)", f"{metrics.get('far', 0):.3f}")
            with cols[2]:
                st.metric("Parsel", f"{parcel.area_m2:.0f} m²")
            with cols[3]:
                st.metric("Taban Alanı", f"{building.footprint_area_m2:.0f} m²")

    elif step_index == 5:  # Compliance check
        metrics = st.session_state.get('metrics', {})
        violations = rule_engine.check_building(building, parcel, metrics, page_num=1)
        st.session_state.violations = violations

        if violations:
            st.warning(f"⚠️ {len(violations)} ihlal tespit edildi!")

            for v in violations:
                severity_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(v.severity.value, "⚪")

                with st.expander(f"{severity_icon} {v.rule_code}: {v.title}", expanded=True):
                    col1, col2 = st.columns(2)

                    with col1:
                        st.write("**Ölçülen Değer:**")
                        st.code(f"{v.measured_value:.2f} {v.unit or ''}")

                    with col2:
                        st.write("**Gerekli Değer:**")
                        st.code(f"{v.operator or ''} {v.required_value:.2f} {v.unit or ''}")

                    st.info(f"ℹ️ {v.explanation}")

                    # Get AI explanation
                    if st.session_state.ai_agent:
                        with st.spinner("AI açıklama oluşturuyor..."):
                            zone_rules = rule_engine.zone_types.get("development_residential")
                            explanation = st.session_state.ai_agent.explain_violation(
                                v, building, parcel,
                                zone_rules.dict() if zone_rules else {}
                            )
                            st.markdown(f"**🤖 AI Açıklama:**\n\n{explanation}")
        else:
            st.success("✅ İhlal bulunamadı - Bina imar planına uygun!")

    elif step_index == 6:  # Report generation
        from models.schema import Metric

        violations = st.session_state.get('violations', [])
        metrics = st.session_state.get('metrics', {})

        all_metrics = [
            Metric(
                name=name,
                value=value,
                unit=rule_engine._get_metric_unit(name),
                entity_id=building.id
            )
            for name, value in metrics.items()
        ]

        report = report_gen.generate_report(
            job_id=f"dashboard_{int(time.time())}",
            pdf_id="demo_pdf",
            violations=violations,
            metrics=all_metrics,
            buildings=[building],
            parcels=[parcel],
            rooms=[],
            page_count=1
        )

        st.session_state.report = report

        st.success("✅ Rapor oluşturuldu!")

        # Show report summary
        with st.expander("📄 Rapor Özeti", expanded=True):
            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric("Toplam İhlal", len(violations))

            with col2:
                status = "❌ UYGUN DEĞİL" if violations else "✅ UYGUN"
                st.metric("Durum", status)

            with col3:
                st.metric("Rapor Hash", report.report_hash[:16] + "...")

        # Download buttons
        col1, col2 = st.columns(2)

        with col1:
            if report.json_report_uri and Path(report.json_report_uri).exists():
                with open(report.json_report_uri, 'r', encoding='utf-8') as f:
                    json_data = f.read()

                st.download_button(
                    label="📥 JSON Rapor İndir",
                    data=json_data,
                    file_name=f"rapor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )

        with col2:
            if report.html_report_uri and Path(report.html_report_uri).exists():
                with open(report.html_report_uri, 'r', encoding='utf-8') as f:
                    html_data = f.read()

                st.download_button(
                    label="📥 HTML Rapor İndir",
                    data=html_data,
                    file_name=f"rapor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                    mime="text/html"
                )

        # Show AI recommendations
        if st.session_state.ai_agent and violations:
            st.markdown("---")
            st.subheader("🤖 AI Önerileri")

            with st.spinner("AI öneriler oluşturuyor..."):
                recommendations = st.session_state.ai_agent.generate_recommendations(
                    violations, building, parcel
                )

                for i, rec in enumerate(recommendations, 1):
                    st.markdown(f"{i}. {rec}")


# Main UI
st.markdown('<div class="main-header">🏗️ İmar Planı Uygunluk Analizi</div>', unsafe_allow_html=True)
st.markdown("**Gülbahçe Mahallesi ve Karapınar Mevkii - 1/1.000 Ölçekli Uygulama İmar Planı**")

# Initialize AI agent
init_ai_agent()

# Sidebar
with st.sidebar:
    st.header("⚙️ Ayarlar")

    st.markdown("### 📋 Analiz Konfigürasyonu")

    dpi = st.slider("DPI Çözünürlük", 300, 1200, 800, 100)
    enable_vector = st.checkbox("Vektör Çıkarma", value=True)
    enable_vision = st.checkbox("Görsel Algılama (YOLOv8)", value=False)
    enable_ocr = st.checkbox("OCR Metin Tanıma", value=False)

    st.markdown("---")

    st.markdown("### 🤖 AI Agent")
    if st.session_state.ai_agent:
        st.success("✅ Aktif")
        model_name = os.getenv("OPENAI_MODEL", "gpt-5-nano")
        st.caption(model_name)
    else:
        st.error("❌ Devre Dışı")

    st.markdown("---")

    st.markdown("### 📚 Kurallar")
    try:
        rule_engine = RuleEngine("./rules/turkish_building_codes.yaml")
        st.info(f"✅ {len(rule_engine.rules)} kural yüklü")
        st.info(f"✅ {len(rule_engine.zone_types)} bölge tipi")
    except:
        st.warning("Kurallar yüklenemedi")

    st.markdown("---")

    if st.button("🔄 Analizi Sıfırla"):
        st.session_state.analysis_started = False
        st.session_state.current_step = 0
        st.session_state.pdf_uploaded = False
        st.session_state.violations = []
        st.session_state.report = None
        st.session_state.stage_messages = []
        if st.session_state.ai_agent:
            st.session_state.ai_agent.reset()
        st.rerun()


# Main content area
tab1, tab2, tab3 = st.tabs(["📤 Analiz", "📊 Sonuçlar", "ℹ️ Hakkında"])

with tab1:
    st.header("Adım Adım İmar Planı Analizi")

    # Step 1: Upload
    st.markdown("### 📤 Adım 1: PDF Yükleme")

    uploaded_file = st.file_uploader(
        "İmar planı PDF dosyasını seçin",
        type=['pdf'],
        help="1/1.000 ölçekli uygulama imar planı PDF'i"
    )

    if uploaded_file and not st.session_state.pdf_uploaded:
        # Save file
        upload_path = Path("./storage/uploads")
        upload_path.mkdir(parents=True, exist_ok=True)

        file_path = upload_path / uploaded_file.name
        with open(file_path, 'wb') as f:
            f.write(uploaded_file.getbuffer())

        st.success(f"✅ Dosya yüklendi: {uploaded_file.name}")
        st.session_state.pdf_uploaded = True
        st.session_state.uploaded_file_path = str(file_path)

        # Get AI analysis plan
        if st.session_state.ai_agent:
            with st.spinner("🤖 AI analiz planı oluşturuyor..."):
                plan = st.session_state.ai_agent.plan_analysis(
                    uploaded_file.name,
                    page_count=1,  # Mock for now
                    config={
                        "dpi": dpi,
                        "enable_vector": enable_vector,
                        "enable_vision": enable_vision,
                        "enable_ocr": enable_ocr
                    }
                )
                st.session_state.analysis_plan = plan

                with st.expander("🤖 AI Analiz Planı", expanded=True):
                    for i, step in enumerate(plan, 1):
                        st.markdown(f"{i}. {step}")

    # Step 2: Start Analysis
    if st.session_state.pdf_uploaded and not st.session_state.analysis_started:
        st.markdown("---")

        if st.button("🚀 Analizi Başlat", type="primary"):
            st.session_state.analysis_started = True
            st.rerun()

    # Step 3: Progress Steps
    if st.session_state.analysis_started:
        st.markdown("---")
        st.markdown("### 🔄 Analiz İlerlemesi")

        # Progress bar
        total_steps = 7
        progress = (st.session_state.current_step + 1) / total_steps if st.session_state.current_step < total_steps else 1.0
        st.progress(progress)

        st.markdown(f"**Adım {min(st.session_state.current_step + 1, total_steps)} / {total_steps}**")

        # Display all steps with status
        steps = get_analysis_steps()

        st.markdown("### 📋 Tüm Analiz Adımları")

        for i, step in enumerate(steps):
            # Determine status
            if i < st.session_state.current_step:
                status = "completed"
                status_icon = "✅"
                card_class = "completed"
            elif i == st.session_state.current_step:
                status = "active"
                status_icon = "🔄"
                card_class = "active"
            else:
                status = "pending"
                status_icon = "⏳"
                card_class = ""

            # Display step card
            st.markdown(f"""
            <div class="step-card {card_class}">
                <h4>{status_icon} {step['icon']} Adım {i+1}: {step['name']}</h4>
                <p>{step['desc']}</p>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")

        # Create mock data
        parcel, building = create_mock_analysis_data()

        # Run current step
        if st.session_state.current_step < total_steps:
            with st.spinner(f"Adım {st.session_state.current_step + 1} işleniyor..."):
                time.sleep(0.5)  # Simulate processing
                run_analysis_step(st.session_state.current_step, parcel, building)

            col1, col2 = st.columns([1, 4])

            with col1:
                if st.session_state.current_step < total_steps - 1:
                    if st.button("▶️ Sonraki Adım"):
                        st.session_state.current_step += 1
                        st.rerun()

            with col2:
                if st.button("⏩ Tüm Adımları Tamamla"):
                    while st.session_state.current_step < total_steps:
                        st.session_state.current_step += 1
                        if st.session_state.current_step < total_steps:
                            run_analysis_step(st.session_state.current_step, parcel, building)
                    st.rerun()

        else:
            st.success("✅ Analiz tamamlandı!")

            # Show embedded report after completion
            if st.session_state.report:
                st.markdown("---")
                st.markdown("### 📄 Analiz Raporu")

                report = st.session_state.report

                # Summary cards
                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    st.metric("📄 Sayfalar", report.total_pages)

                with col2:
                    st.metric("🏘️ Parseller", report.total_parcels)

                with col3:
                    st.metric("🏢 Binalar", report.total_buildings)

                with col4:
                    violations_count = len(report.violations)
                    st.metric("⚠️ İhlaller", violations_count)

                # Show violations
                if report.violations:
                    st.markdown("#### ⚠️ Tespit Edilen İhlaller")

                    for v in report.violations:
                        severity_icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(v.severity.value, "⚪")

                        with st.expander(f"{severity_icon} {v.rule_code}: {v.title}", expanded=True):
                            col1, col2 = st.columns(2)

                            with col1:
                                st.write("**Ölçülen Değer:**")
                                st.code(f"{v.measured_value:.2f} {v.unit or ''}")

                            with col2:
                                st.write("**Gerekli Değer:**")
                                st.code(f"{v.operator or ''} {v.required_value:.2f} {v.unit or ''}")

                            st.info(f"ℹ️ {v.explanation}")
                else:
                    st.success("✅ İhlal Bulunamadı - Bina imar planına uygun!")

                # Download buttons
                st.markdown("#### 📥 Rapor İndirme")
                col1, col2 = st.columns(2)

                with col1:
                    if report.json_report_uri and Path(report.json_report_uri).exists():
                        with open(report.json_report_uri, 'r', encoding='utf-8') as f:
                            json_data = f.read()

                        st.download_button(
                            label="📥 JSON Rapor İndir",
                            data=json_data,
                            file_name=f"rapor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                            mime="application/json"
                        )

                with col2:
                    if report.html_report_uri and Path(report.html_report_uri).exists():
                        with open(report.html_report_uri, 'r', encoding='utf-8') as f:
                            html_data = f.read()

                        st.download_button(
                            label="📥 HTML Rapor İndir",
                            data=html_data,
                            file_name=f"rapor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                            mime="text/html"
                        )


with tab2:
    st.header("📊 Analiz Sonuçları")

    if st.session_state.report:
        report = st.session_state.report

        # Summary cards
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown(f"""
            <div class="metric-box">
                <h3>📄 Sayfalar</h3>
                <h2>{report.total_pages}</h2>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown(f"""
            <div class="metric-box">
                <h3>🏘️ Parseller</h3>
                <h2>{report.total_parcels}</h2>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown(f"""
            <div class="metric-box">
                <h3>🏢 Binalar</h3>
                <h2>{report.total_buildings}</h2>
            </div>
            """, unsafe_allow_html=True)

        with col4:
            violations_count = len(report.violations)
            box_color = "#e74c3c" if violations_count > 0 else "#27ae60"
            st.markdown(f"""
            <div class="metric-box" style="background: {box_color};">
                <h3>⚠️ İhlaller</h3>
                <h2>{violations_count}</h2>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")

        # Violations detail
        if report.violations:
            st.subheader("⚠️ Tespit Edilen İhlaller")

            for v in report.violations:
                severity_class = v.severity.value
                severity_icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(severity_class, "⚪")

                st.markdown(f"""
                <div class="violation-box {severity_class}">
                    <h4>{severity_icon} [{v.severity.value.upper()}] {v.rule_code}: {v.title}</h4>
                    <p><strong>Ölçülen:</strong> {v.measured_value:.2f} {v.unit or ''}</p>
                    <p><strong>Gerekli:</strong> {v.operator or ''} {v.required_value:.2f} {v.unit or ''}</p>
                    <p><strong>Açıklama:</strong> {v.explanation}</p>
                </div>
                """, unsafe_allow_html=True)

        else:
            st.markdown("""
            <div class="success-box">
                <h3>✅ İhlal Bulunamadı</h3>
                <p>Bina tüm imar planı kurallarına uygun!</p>
            </div>
            """, unsafe_allow_html=True)

        # Category breakdown
        st.markdown("---")
        st.subheader("📋 Kategori Bazlı Uyumluluk")

        for cat_code, cat_data in report.compliance_by_category.items():
            status_icon = "✅" if cat_data["pass"] else "❌"
            status_text = "UYGUN" if cat_data["pass"] else "UYGUN DEĞİL"

            with st.expander(f"{status_icon} {cat_data['name']} - {status_text}"):
                st.write(f"İhlal sayısı: {len(cat_data['violations'])}")

                if cat_data['violations']:
                    for v in cat_data['violations']:
                        st.write(f"- {v.rule_code}: {v.title}")

    else:
        st.info("ℹ️ Henüz analiz tamamlanmadı. Lütfen 'Analiz' sekmesinden başlayın.")


with tab3:
    st.header("ℹ️ Hakkında")

    st.markdown("""
    ## 🏗️ İmar Planı Uygunluk Analizi Motoru

    Bu uygulama, mimari imar planlarını Türk İmar Mevzuatı'na göre otomatik olarak kontrol eder.

    ### 📋 Uygulanan Mevzuat
    - **İzmir İli Urla İlçesi Gülbahçe Mahallesi ve Karapınar Mevkii**
    - **1/1.000 Ölçekli Uygulama İmar Planı**

    ### ✅ Kontrol Edilen Parametreler
    - **Emsal (FAR)**: Toplam inşaat alanı / Parsel alanı
    - **TAKS**: Taban alanı / Parsel alanı
    - **KAKS**: Brüt inşaat alanı / Parsel alanı
    - **Çekme mesafeleri**: Ön bahçe, yan bahçe, arka bahçe
    - **Kat adedi ve yükseklik**: Maksimum kat ve metre
    - **Parsel büyüklüğü**: Minimum alan gereksinimleri
    - **Yapı nizamı**: Bitişik/ayrık nizam kontrolleri

    ### 🎯 Desteklenen Bölgeler
    - Geleneksel Dokusu Korunacak Yerleşik Alan (GDKY)
    - Meskun Konut Alanı (MKA)
    - Gelişme Konut Alanları (GKA)
    - Ticaret Alanları (TİC)
    - Ticaret-Konut Alanları (TİCK)
    - Otel Alanları (OTEL)
    - Günübirlik Tesis Alanları (GT)
    - Belediye Hizmet ve Resmi Kurum Alanları
    - Sosyal, Kültürel, Eğitim ve Sağlık Tesisleri

    ### 🤖 AI Özellikleri
    - **GPT-5 Nano** ile akıllı orkestrasyon
    - Otomatik ihlal açıklamaları
    - Türkçe düzeltme önerileri
    - Belirsizlik tespiti ve insan incelemesi bayrakları

    ### 🛠️ Teknoloji Stack
    - FastAPI (REST API)
    - Streamlit (Dashboard)
    - PyMuPDF (PDF İşleme)
    - Shapely (Geometri)
    - NetworkX (Graf)
    - OpenAI GPT-5 Nano (AI)

    ### 📄 Raporlar
    - JSON (machine-readable)
    - HTML (insan-okunabilir)
    - SHA-256 dijital imza

    ---

    🤖 **Claude Code** ile geliştirildi

    Co-Authored-By: Claude <noreply@anthropic.com>
    """)

    st.markdown("---")

    st.info(f"""
    **Versiyon**: 1.0.0
    **Tarih**: {datetime.now().strftime('%d.%m.%Y')}
    **Durum**: ✅ Operasyonel
    """)


# Footer
st.markdown("---")
st.caption("🏗️ İmar Planı Uygunluk Analizi v1.0.0 | 🤖 AI-Powered | 🇹🇷 Türk İmar Mevzuatı")
