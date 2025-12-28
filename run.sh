#!/bin/bash
# Quick start script for the Intelligent Financial Document Analysis System

echo "🚀 Starting Intelligent Financial Document Analysis System"
echo "=========================================================="

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source .venv/bin/activate

# Check if dependencies are installed
if ! python -c "import streamlit" 2>/dev/null; then
    echo "📥 Installing dependencies..."
    pip install --upgrade pip
    pip install -r requirements.txt
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Warning: Ollama doesn't seem to be running."
    echo "   Please start Ollama: ollama serve"
    echo "   And pull the model: ollama pull gemma:2b"
    echo ""
    read -p "Continue anyway? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Create necessary directories
mkdir -p data/documents data/vector_store data/regulations

# Run Streamlit app
echo "🎯 Starting Streamlit application..."
echo "   Open http://localhost:8501 in your browser"
echo ""
streamlit run app.py

