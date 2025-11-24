import sys
import struct
print(struct.calcsize("P") * 8)
print(f"Python: {sys.version}")
try:
    from PyQt5.QtCore import QT_VERSION_STR
    print(f"Qt: {QT_VERSION_STR}")
except Exception as e:
    print(f"Error: {e}")