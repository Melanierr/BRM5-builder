# BRM5 RGE Builder ( WIP )

## Current status

The user has tested a simple building in Roblox and reports that the app is working as intended so far. The Enter submission update is included in this check. A packaged Windows executable has not been built or released.

## Required dependencies

Python 3.12+ and pip package for Python, run:
```
py -3 -m pip install -r requirements.txt
```
To run the program without a console window, double-click `run.bat` or run this from CMD:
```
pyw -3 main.py
```
Use `py -3 main.py` only when you want to see startup errors in a console.
## How to generate an Instruction
1. Configure the preset for the plan in **Settings**
2. Go to **Build Plan** and click on **Copy AI Format**
3. Prompt your AI agent on what to build along with the text copied
4. After generating, compile the script in the **Build Plan** tab, the program will auto switch to the Main tab which has list of commands in queue
5. Click on **Execute** to start
```
Make sure you switch to Roblox and hover your mouse above the RGE command bar before running the program
```
I will update the Help tab for further tutorial on how to do it 👀👀👀

Projects save the instruction JSON, World ID, primitive UUIDs, and source path in an `.rgeproj` file
