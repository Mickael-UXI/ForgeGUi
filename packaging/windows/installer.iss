; Inno Setup recipe of ForgeStudio-Setup-X.Y.Z.exe.
; Build: iscc /DVersion=X.Y.Z packaging\windows\installer.iss   (after scripts\build_app.py folder)

#ifndef Version
  #error Pass the version with /DVersion=X.Y.Z
#endif
#define Root "..\.."

[Setup]
; The id must never change: it is how an update finds the installed version.
AppId={{6C0E1B7A-5C1D-4F0E-9B5E-7F2B7B1C9A41}
AppName=Forge Studio
AppVersion={#Version}
AppPublisher=Forge Studio MCP contributors
AppPublisherURL=https://github.com/Mickael-UXI/ForgeGUi
AppSupportURL=https://github.com/Mickael-UXI/ForgeGUi/issues
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Forge Studio
DisableProgramGroupPage=yes
; For the current user, without administrator rights, unless the user chooses all users.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ChangesEnvironment=yes
CloseApplications=yes
OutputDir={#Root}\dist
OutputBaseFilename=ForgeStudio-Setup-{#Version}
SetupIconFile=forge.ico
UninstallDisplayIcon={app}\ForgeStudio.exe
LicenseFile={#Root}\LICENSE
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
en.PathTask=Let me type "forge" in a terminal (adds it to PATH)
ptbr.PathTask=Usar o comando "forge" no terminal (adiciona ao PATH)

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "addtopath"; Description: "{cm:PathTask}"; Flags: unchecked

[InstallDelete]
; Files of an older version must not stay beside the new ones.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Root}\dist\folder\ForgeStudio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Forge Studio"; Filename: "{app}\ForgeStudio.exe"
Name: "{autodesktop}\Forge Studio"; Filename: "{app}\ForgeStudio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ForgeStudio.exe"; Description: "{cm:LaunchProgram,Forge Studio}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Blender's Python leaves compiled files beside the worker's source.
Type: filesandordirs; Name: "{app}\_internal"

[Code]
const
  MachineKey = 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment';

function PathRoot: Integer;
begin
  if IsAdminInstallMode then Result := HKEY_LOCAL_MACHINE else Result := HKEY_CURRENT_USER;
end;

function PathKey: String;
begin
  if IsAdminInstallMode then Result := MachineKey else Result := 'Environment';
end;

{ The entries of PATH without ours. Everything else keeps its order and spelling. }
function PathWithoutUs(const Current: String): String;
var
  Rest, Part: String;
  Cut: Integer;
begin
  Result := '';
  Rest := Current;
  while Rest <> '' do begin
    Cut := Pos(';', Rest);
    if Cut = 0 then Cut := Length(Rest) + 1;
    Part := Copy(Rest, 1, Cut - 1);
    Delete(Rest, 1, Cut);
    if (Part <> '') and (CompareText(RemoveBackslash(Part), ExpandConstant('{app}')) <> 0) then begin
      if Result <> '' then Result := Result + ';';
      Result := Result + Part;
    end;
  end;
end;

procedure SetPath(const Add: Boolean);
var
  Current, Wanted: String;
begin
  if not RegQueryStringValue(PathRoot, PathKey, 'Path', Current) then Current := '';
  Wanted := PathWithoutUs(Current);
  if Add then begin
    if Wanted <> '' then Wanted := Wanted + ';';
    Wanted := Wanted + ExpandConstant('{app}');
  end;
  if (Length(Wanted) <> Length(Current)) or (Add and (Wanted <> Current)) then
    RegWriteExpandStringValue(PathRoot, PathKey, 'Path', Wanted);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('addtopath') then SetPath(True);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then SetPath(False);
end;
