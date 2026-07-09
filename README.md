# Installation
1. Download *main.py* and *requirements.txt*
2. Install dependencies (run it in the directory containing file *requirements.txt*):
   ```
   pip install -r requirements.txt
   ```

# Usage
## Typical usage:
1. Run
   ```
   python main.py
   ```
2. Enter the required values (example):
   ```
   Enter mods collection url or id: https://steamcommunity.com/sharedfiles/filedetails/?id=1884025115
   Enter output dir (leave empty for RimWorld mod lists dir):
   Enter mod list name (leave empty for default name): Vanilla Expanded
   Mod list saved to "C:\Users\Laska\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\ModLists\Vanilla Expanded.rml"
   ```

 ## Using launch arguments
 ```
 usage: main.py [-h] [-u --collection-url | -i --collection-id] [-o --output-dir | --known-output-dir {default}] [-n --name]

RimWorld Steam mod collection to mod list parser.

options:
  -h, --help            show this help message and exit
  -u, --collection-url
                        Rimworld mods collection url.
  -i, --collection-id 
                        Rimworld mods collection id.
  -o, --output-dir 
                        Mod list file save directory.
  --known-output-dir {default}
                        A known location for the mods list save. 
                        default - Default RimWorld mod lists directory (C:\Users\USER\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\ModLists)
  -n, --name            Mod list name.
  ```
 1. Run
    ```
    python main.py -i 1884025115 -n "Vanilla Expanded" --known-output-dir default
    ```
