# Sport HUD for Media/Radio

This standalone iDrive plugin runs without NBT Manager. It adds **Media/Radio → Sport HUD** and uses the same renderer as the Manager app. Both have Classic, G-Meter, Output, Warm-up, Shift and M View.

**Experimental.** The plugin loads inside BMW's HMI process. A faulty installation can disable iDrive and require professional recovery. It requires a factory windshield HUD, compatible NBT Evo hardware and existing authorized administrative access to the OMAP head unit. The ZIP provides no credentials or access tools. This is not a phone package.

## Compatibility

The installer checks the actual AppFramework, CoreFramework and Screen libraries before changing the head unit. The matched combinations come from X20511I, Y21432J and Y24073J. Offline tests exercised the car data callbacks on these three AppFramework versions. They did not verify physical HUD projection or menu behavior on each vehicle. The G30 is the reference car. G01 compatibility remains unverified.

The HUD needs an 800 × 480 secondary display and 277 × 160 navigation video output. The installer cannot check the windshield connection. Run **Test HUD link** in Park before using **Start HUD**.

## Install or upgrade

1. Download the standalone ZIP and its matching `.sha256` file. Verify the checksum on your computer, then extract the ZIP. Keep the directory structure intact.
2. Park in P. Keep iDrive powered, cancel navigation and disconnect Android Auto. Stop both copies of Sport HUD if present and turn off Manager autostart for Sport HUD. Never run both editions together.
3. Using your existing authorized connection, copy the extracted directory to a temporary writable location on the OMAP head unit, outside the Plugins directory. Preserve file permissions. From that directory, run the read-only check below in the head unit shell.

```sh
sh install.sh preflight
```

4. Check the reported library profile, available space and current installation. If the check refuses the car, stop. For a first installation run `sh install.sh install`. To replace the existing **Media/Radio** plugin run `sh install.sh upgrade`. The Manager app is separate.
5. Keep the recovery ID printed during an upgrade. Restart iDrive only after the script succeeds and restores the read-only mount. It never requests a restart on its own. If power or the connection is lost, check the plugin, backup and mount state before restarting or repeating the operation.

The installer uses connector 221 and menu focus ID 32759. It checks for conflicts with installed plugins and can upgrade the previous Sport HUD connector 210. Older saved Sprint or Afterburner choices open in Classic. Other valid settings carry over.

## Check the windshield

1. Stay in P. Enable the navigation display on the HUD. Open **Media/Radio → Sport HUD → Test HUD link**. This briefly uses a temporary network alias and talks to the display service without drawing a frame or starting route guidance.
2. Wait for **HUD link OK 277x160**. A failure leaves display mode off. The renderer log on the head unit is `/dev/shmem/sport-hud.log`. Save it before starting another session.
3. After a successful check, choose **HUD layout** and **Start HUD**. Compare gear and idle RPM with the factory instruments. Choose **Stop HUD** and confirm the projection clears. Stop using the plugin if readings or handoff are incorrect.

**Tachometer settings** changes the scale and red band. **Display and recovery** controls brightness, accent and automatic resume after an interruption. M View has a fixed palette. The plugin loads with iDrive, but the HUD starts only on request.

## Restore or remove

Stop Sport HUD before making changes. From the extracted kit on the head unit, use `sh install.sh rollback BACKUP_ID` to restore a saved plugin and its settings. Replace `BACKUP_ID` with the recorded ID. A rollback to a conflicting older connector or menu entry will be refused. To remove the plugin use `sh install.sh remove`. Restart iDrive after a successful operation.

Backups remain under `/fs/sda0/opt/hmi/ID5/data/ro/SportHUD-backups` on the head unit. No backups, credentials or BMW libraries are included in the release.
