"""Import this before pandas to fix broken bottleneck/numexpr."""
import sys, types
for mod in ('bottleneck', 'numexpr'):
    m = types.ModuleType(mod)
    m.__version__ = '0.0.0'
    sys.modules[mod] = m
