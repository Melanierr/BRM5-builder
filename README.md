# BRM5 RGE Builder ( WIP )

Flet desktop app for writing or loading JSON building instructions, compiling them into an editable RGE command queue, and sending that queue to the Roblox RGE command bar.

## Required dependencies

Python 3.12+ and pip package for Python, run:
```
py -3 -m pip install -r requirements.txt
```
To run the program, open CMD in the program's folder and run: 
```
py -3 main.py
```

## Build and send

1. Open **Settings** and enter the World ID and source UUIDs and a starting position required by the plan.
2. Open **Build Plan**. Load JSON or type/paste it into the editor, then choose **Compile**.
3. Review/edit the commands on **Main**, then choose **Execute** to queue up the commands.
4. Switch to Roblox, place the pointer over the RGE command bar, and press the configured Run key (F6 by default).

Pause (F10) waits after the command in progress. Run resumes at the next unsent command. 
Exit (F7) aborts and clears the queue. The sender checks Roblox focus, window position, and pointer position before sending

Projects save the instruction JSON, World ID, primitive UUIDs, and source path in an `.rgeproj` file.
