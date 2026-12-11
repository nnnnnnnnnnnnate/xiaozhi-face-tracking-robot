$ErrorActionPreference = 'Stop'
$env:IDF_TOOLS_PATH = 'C:\Espressif\tools'
$env:IDF_PATH = 'D:\esp\v6.0.2\esp-idf'
$env:IDF_PYTHON_ENV_PATH = 'C:\Espressif\tools\python\v6.0.2\venv'
$env:IDF_CCACHE_ENABLE = '1'
$env:ESP_IDF_VERSION = '6.0'
$env:IDF_VERSION = '6.0.2'
$env:OPENOCD_SCRIPTS = 'C:\Espressif\tools\openocd-esp32\v0.12.0-esp32-20260424\openocd-esp32\share\openocd\scripts'
$env:ESP_ROM_ELF_DIR = 'C:\Espressif\tools\esp-rom-elfs\20241011/'
$toolsPath = 'C:\Espressif\tools\ccache\4.12.1\ccache-4.12.1-windows-x86_64;C:\Espressif\tools\cmake\4.0.3\bin;C:\Espressif\tools\dfu-util\0.11\dfu-util-0.11-win64;C:\Espressif\tools\esp-clang\esp-20.1.1_20250829\esp-clang\bin;C:\Espressif\tools\esp-rom-elfs\20241011\;C:\Espressif\tools\esp32ulp-elf\2.38_20240113\esp32ulp-elf\bin;C:\Espressif\tools\esp32ulp-elf\2.38_20240113\esp32ulp-elf\esp32ulp-elf\bin;C:\Espressif\tools\idf-exe\1.0.3\;C:\Espressif\tools\ninja\1.12.1\;C:\Espressif\tools\openocd-esp32\v0.12.0-esp32-20260424\openocd-esp32\bin;C:\Espressif\tools\riscv32-esp-elf-gdb\17.1_20260402\riscv32-esp-elf-gdb\bin;C:\Espressif\tools\riscv32-esp-elf\esp-15.2.0_20251204\riscv32-esp-elf\bin;C:\Espressif\tools\riscv32-esp-elf\esp-15.2.0_20251204\riscv32-esp-elf\riscv32-esp-elf\bin;C:\Espressif\tools\xtensa-esp-elf-gdb\17.1_20260402\xtensa-esp-elf-gdb\bin;C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin;C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\xtensa-esp-elf\bin;C:\Espressif\tools\python\v6.0.2\venv\Scripts'
# Clean system path (no Git-Bash mingw dirs inherited) — otherwise idf.py
# misdetects an MSys environment and refuses to build.
$systemPath = 'C:\Windows\system32;C:\Windows;C:\Windows\System32\Wbem;C:\Windows\System32\WindowsPowerShell\v1.0\;C:\Windows\System32\OpenSSH\;C:\Program Files\Git\cmd;C:\Espressif\tools\git\bin;C:\Espressif\tools\git\cmd;C:\Users\123\.espressif\eim_gui;C:\Users\123\AppData\Local\Microsoft\WindowsApps;D:\Users\123\AppData\Local\Programs\Microsoft VS Code\bin;C:\Users\123\AppData\Local\Python\bin;D:\esp\v6.0.2\esp-idf'
$env:PATH = $toolsPath + ';' + $systemPath
# Git Bash re-injects MSYSTEM into native children it spawns; idf.py refuses to
# run while it's set. Strip it here so the python child is clean.
Remove-Item 'Env:MSYSTEM' -ErrorAction SilentlyContinue
Remove-Item 'Env:MSYSTEM_CHOST' -ErrorAction SilentlyContinue
Remove-Item 'Env:MSYSTEM_PREFIX' -ErrorAction SilentlyContinue
Set-Location 'C:\Users\123\Documents\Dzc\xiaozhi'
& 'C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe' 'D:\esp\v6.0.2\esp-idf\tools\idf.py' build
exit $LASTEXITCODE