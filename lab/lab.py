import subprocess, sys
sys.exit(subprocess.run([sys.executable, "-u", "scripts/boot_test.py", sys.argv[1], "--architecture", "arm64", "--timeout", "2400"]).returncode)
