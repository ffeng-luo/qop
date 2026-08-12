import sys
import os

# Ensure the project root is on sys.path so that `import quantum` resolves
# to the top-level quantum package rather than tests/quantum.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
