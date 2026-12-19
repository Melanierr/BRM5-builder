# BRM5 RGE Builder

Flet desktop app for writing or loading JSON building instructions, compiling them into an editable RGE command queue, and sending that queue to the Roblox RGE command bar.

## Start

Double-click `Run BRM5 Builder.bat`. It uses the app's virtual environment when present and leaves the console open if startup fails.

## Build and send

1. Open **Settings** and enter the World ID and source UUIDs required by the plan.
2. Open **Build Plan**. Load JSON or type/paste it into the editor, then choose **Compile instructions**.
3. Review/edit the commands on **Main**, then choose **Arm command queue**.
4. Switch to Roblox, place the pointer over the RGE command bar, and press the configured Run key (F6 by default).

Pause (F10) waits after the command in progress. Run resumes at the next unsent command. Exit (F7) aborts and clears the queue. The sender checks Roblox focus, window position, and pointer position before sending. It waits 0.5 seconds between commands but does not inspect RGE's green/error response, so review the queue and begin with a small build.

Projects save the instruction JSON, World ID, primitive UUIDs, and source path in an `.rgeproj` file.
