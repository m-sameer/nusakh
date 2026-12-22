#!/bin/bash
# Setup script for nusakh development environment
# This installs dependencies and configures pre-commit hooks

set -e

echo "======================================"
echo "Setting up nusakh development environment"
echo "======================================"
echo ""

# Check Python
echo "✓ Checking Python..."
python3 --version

# Install development dependencies
echo ""
echo "📦 Installing development dependencies..."
pip3 install -r requirements-dev.txt

# Install pre-commit hooks
echo ""
echo "🔧 Installing pre-commit hooks..."
if command -v pre-commit &> /dev/null; then
    pre-commit install
    echo "✅ Pre-commit hooks installed!"
    echo ""
    echo "   README.md will now auto-generate on each commit."
else
    echo "⚠️  pre-commit not found. Install manually:"
    echo "   pip3 install pre-commit"
    echo "   pre-commit install"
fi

echo ""
echo "======================================"
echo "✅ Setup complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo "1. Enable Zenodo webhook: https://zenodo.org/account/settings/github/"
echo "2. Run validation: python3 scripts/validate_tei.py"
echo "3. Generate README manually (if needed): cog -r README.md.cog"
echo ""
