"""Install the optional MongoDB driver into the isolated dependencies directory."""
import argparse
import importlib.metadata
from pathlib import Path
import subprocess
import sys

DIRECTORY = Path(__file__).resolve().parent / '.browser-deps'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install',))
    parser.parse_args()
    versions = {d.metadata['Name'].lower(): d.version for d in importlib.metadata.distributions(path=[str(DIRECTORY)])}
    if 'pymongo' in versions and 'dnspython' in versions:
        return
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                    '--upgrade', '--target', str(DIRECTORY), 'pymongo>=4.10,<5', 'dnspython>=2.6,<3'], check=True)

if __name__ == '__main__':
    main()
