#!/bin/bash

echo "🚀 Starting Architectural Plan Compliance Analyzer Dashboard"
echo ""
echo "📍 Dashboard URL: http://localhost:8501"
echo ""
echo "Press Ctrl+C to stop"
echo ""

cd "$(dirname "$0")"

# Check if .env exists
if [ ! -f .env ]; then
    echo "⚠️  Warning: .env file not found"
    echo "Creating .env with default values..."
    cp .env.example .env 2>/dev/null || echo "OPENAI_API_KEY=your_key_here" > .env
fi

# Run streamlit
streamlit run dashboard.py \
    --server.port=8501 \
    --server.address=localhost \
    --theme.base=light \
    --theme.primaryColor="#3498db" \
    --theme.backgroundColor="#ffffff" \
    --theme.secondaryBackgroundColor="#f8f9fa"
