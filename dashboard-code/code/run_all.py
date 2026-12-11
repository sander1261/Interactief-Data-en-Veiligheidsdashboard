import subprocess
import sys
import time
from pathlib import Path

path = Path(__file__).resolve().parents[1]


files = [path / "./code/api_geodata.py", 
path / "./code/api_socioeconomic_data.py",
path / "./code/download_crime_monthly.py",
path / "./code/income_time_series.py",
path / "./code/population_time_series.py",
path / "./code/create_crime_lookup.py",
path / "./code/crime_type_time_series_monthly.py"
]

loop_time = time.time()
for file in files:
    print(f"Running {file}...")
    result = subprocess.run([sys.executable, file], capture_output=True, text=True)
    print(result.stdout)
    if result.returncode != 0:
        print(f"Error in {file}: {result.stderr}")
        sys.exit(1)
    print(f"{file} completed successfully\n")

finish_time = time.time()

print("It took all scripts to run:", (finish_time-loop_time), "minutes!")