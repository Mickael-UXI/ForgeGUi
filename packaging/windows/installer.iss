; Inno Setup recipe of ForgeStudio-Setup-X.Y.Z.exe.
; Build: iscc /DVersion=X.Y.Z packaging\windows\installer.iss   (after scripts\build_app.py folder,
; which also draws the pictures and measures the program)
;
; What a person sees is one light page of our own, then the progress, then the end. A silent
; installation uses none of it: /VERYSILENT /TASKS=desktopicon,addtopath

#ifndef Version
  #error Pass the version with /DVersion=X.Y.Z
#endif
#define Root "..\.."
#include "..\..\dist\installer\size.iss"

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
DisableWelcomePage=yes
DisableReadyPage=yes
; For the current user, without administrator rights. /ALLUSERS installs for everyone.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
ShowLanguageDialog=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ChangesEnvironment=yes
CloseApplications=yes
OutputDir={#Root}\dist
OutputBaseFilename=ForgeStudio-Setup-{#Version}
SetupIconFile=forge.ico
UninstallDisplayIcon={app}\ForgeStudio.exe
WizardStyle=modern
WizardResizable=no
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
en.Tagline=Models, sounds and screens%nfor your game, made with AI.
ptbr.Tagline=Modelos, sons e telas%npara o seu jogo, feitos com IA.
en.Install=Install
ptbr.Install=Instalar
en.InstallWords=Only for you. No administrator password is needed.
ptbr.InstallWords=Só para você. Não precisa de senha de administrador.
en.EveryoneWords=For everyone who uses this computer.
ptbr.EveryoneWords=Para todos que usam este computador.
en.Installing=Installing
ptbr.Installing=Instalando
en.InstallingWords=This takes about a minute.
ptbr.InstallingWords=Leva cerca de um minuto.
en.Done=All set
ptbr.Done=Tudo pronto
en.DoneWords=You find Forge Studio in the Start menu.
ptbr.DoneWords=O Forge Studio está no menu Iniciar.
en.Stopped=One moment
ptbr.Stopped=Um momento
en.PartApp=Forge Studio for Windows
ptbr.PartApp=Forge Studio para Windows
en.PartServer=The server for Claude, ChatGPT and other AIs
ptbr.PartServer=O servidor para Claude, ChatGPT e outras IAs
en.PartBlender=Blender, if it is missing
ptbr.PartBlender=Blender, se ainda não tiver
en.Included=Included
ptbr.Included=Incluído
en.Later=In the app
ptbr.Later=Pelo app
en.Folder=Folder
ptbr.Folder=Pasta de instalação
en.Change=Change
ptbr.Change=Alterar
en.ChooseFolder=Where should Forge Studio be installed?
ptbr.ChooseFolder=Onde instalar o Forge Studio?
en.DesktopTask=Shortcut on the desktop
ptbr.DesktopTask=Atalho na área de trabalho
en.PathTask=Let me type "forge" in a terminal (adds it to PATH)
ptbr.PathTask=Usar o comando "forge" no terminal (adiciona ao PATH)
en.Licence=Free and open source, MIT licence.
ptbr.Licence=Grátis e de código aberto, licença MIT.
en.NoRoom=There is not enough free space on this disk. Choose another folder.
ptbr.NoRoom=Não há espaço livre suficiente nesse disco. Escolha outra pasta.
en.NoEntry=Forge Studio may not write to this folder. Choose another one.
ptbr.NoEntry=O Forge Studio não pode gravar nessa pasta. Escolha outra.

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopTask}"; Flags: unchecked
Name: "addtopath"; Description: "{cm:PathTask}"; Flags: unchecked

[InstallDelete]
; Files of an older version must not stay beside the new ones.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Root}\dist\installer\*.bmp"; Flags: dontcopy
Source: "{#Root}\dist\folder\ForgeStudio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Forge Studio"; Filename: "{app}\ForgeStudio.exe"
Name: "{autodesktop}\Forge Studio"; Filename: "{app}\ForgeStudio.exe"; Check: Wants('desktopicon')

[Run]
Filename: "{app}\ForgeStudio.exe"; Description: "{cm:LaunchProgram,Forge Studio}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Blender's Python leaves compiled files beside the worker's source.
Type: filesandordirs; Name: "{app}\_internal"

[Code]
const
  MachineKey = 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment';
  { The page, in units of a normal screen. }
  PageWide = 860;
  PageHigh = 560;
  RightAt = 316;
  RightWide = 520;
  CardColour = $F8F5F5;  { blue, green, red }
  Ink = $1A1717;
  Soft = $6B6262;
  WalkerWide = 48;

type
  { A round button. Setup's own button lies under it and keeps the keyboard and screen readers. }
  TPill = record
    Real: TNewButton;
    Face: TPanel;
    Picture: TBitmapImage;
    Words: TLabel;
    Name: String;
    Looks: String;
  end;

var
  Scale: Integer;
  Main, Quiet, Change: TPill;
  Title, Words: TNewStaticText;
  Page: TWizardPage;
  FolderText: TNewStaticText;
  Desktop, Terminal: TNewCheckBox;
  Track, Fill: TPanel;
  Walker: TBitmapImage;
  Beat: Integer;

{ --- drawing --- }

{ One scale for both directions, so that nothing is stretched. }
function U(const Units: Integer): Integer;
begin
  Result := ScaleY(Units * 10) div 10;
end;

function PictureScale: Integer;
var
  Wanted: Integer;
begin
  Wanted := U(1000) div 10;
  Result := 250;
  if Wanted <= 206 then Result := 200;
  if Wanted <= 181 then Result := 175;
  if Wanted <= 155 then Result := 150;
  if Wanted <= 130 then Result := 125;
  if Wanted <= 104 then Result := 100;
end;

procedure Load(const Image: TBitmapImage; const Name: String);
var
  FileName: String;
begin
  FileName := Name + '-' + IntToStr(Scale) + '.bmp';
  if not FileExists(ExpandConstant('{tmp}\') + FileName) then ExtractTemporaryFile(FileName);
  Image.Bitmap.LoadFromFile(ExpandConstant('{tmp}\') + FileName);
end;

function Picture(const Parent: TWinControl; const Name: String; const X, Y, Wide, High: Integer): TBitmapImage;
begin
  Result := TBitmapImage.Create(WizardForm);
  Result.Parent := Parent;
  Result.Stretch := True;
  Result.SetBounds(U(X), U(Y), U(Wide), U(High));
  Load(Result, Name);
end;

function Text(const Parent: TWinControl; const Caption: String; const X, Y, Size, Ground, Colour: Integer): TNewStaticText;
begin
  Result := TNewStaticText.Create(WizardForm);
  Result.Parent := Parent;
  Result.AutoSize := True;
  Result.Color := Ground;
  Result.Font.Size := Size;
  Result.Font.Color := Colour;
  Result.Caption := Caption;
  Result.Left := U(X);
  Result.Top := U(Y);
end;

function Block(const Parent: TWinControl; const X, Y, Wide, High, Colour: Integer): TPanel;
begin
  Result := TPanel.Create(WizardForm);
  Result.Parent := Parent;
  Result.BevelOuter := bvNone;
  Result.ParentBackground := False;
  Result.Color := Colour;
  Result.SetBounds(U(X), U(Y), U(Wide), U(High));
end;

procedure Place(const Control: TControl; const X, Y, Wide, High: Integer);
begin
  Control.SetBounds(U(X), U(Y), U(Wide), U(High));
end;

{ --- round buttons --- }

procedure Show(var Pill: TPill);
var
  Looks, Caption: String;
begin
  Pill.Face.Visible := Pill.Real.Visible;
  if not Pill.Real.Visible then Exit;
  Looks := Pill.Name;
  if Pill.Real.Focused then Looks := Looks + '-on'
  else if not Pill.Real.Enabled and (Pill.Name = 'main') then Looks := Looks + '-off';
  if Looks <> Pill.Looks then Load(Pill.Picture, Looks);
  Pill.Looks := Looks;
  Caption := Pill.Real.Caption;
  StringChangeEx(Caption, '&', '', True);
  StringChangeEx(Caption, ' >', '', True);
  Pill.Words.Caption := Caption;
  if (Pill.Name <> 'main') and not Pill.Real.Enabled then Pill.Words.Font.Color := $B0A8A8
  else if Pill.Name = 'main' then Pill.Words.Font.Color := clWhite
  else Pill.Words.Font.Color := Ink;
  Pill.Words.Left := (Pill.Face.Width - Pill.Words.Width) div 2;
  Pill.Words.Top := (Pill.Face.Height - Pill.Words.Height) div 2;
end;

procedure ShowAll;
begin
  Show(Main);
  Show(Quiet);
  Show(Change);
end;

procedure FocusMoved(Sender: TObject);
begin
  ShowAll;
end;

procedure MainPressed(Sender: TObject);
begin
  if Main.Real.Enabled then Main.Real.OnClick(Main.Real);
end;

procedure QuietPressed(Sender: TObject);
begin
  if Quiet.Real.Enabled then Quiet.Real.OnClick(Quiet.Real);
end;

procedure ChangePressed(Sender: TObject);
begin
  if Change.Real.Enabled then Change.Real.OnClick(Change.Real);
end;

procedure Dress(var Pill: TPill; const Real: TNewButton; const Name: String; const Wide, High: Integer; const Pressed: TNotifyEvent);
begin
  Pill.Real := Real;
  Pill.Name := Name;
  Pill.Looks := Name;
  Pill.Face := Block(Real.Parent, 0, 0, Wide, High, clWhite);
  Pill.Face.SetBounds(Real.Left, Real.Top, U(Wide), U(High));
  Pill.Picture := Picture(Pill.Face, Name, 0, 0, Wide, High);
  Pill.Words := TLabel.Create(WizardForm);
  Pill.Words.Parent := Pill.Face;
  Pill.Words.Transparent := True;
  Pill.Words.Font.Style := [fsBold];
  if Name = 'main' then Pill.Words.Font.Size := 11 else Pill.Words.Font.Size := 9;
  Pill.Face.OnClick := Pressed;
  Pill.Picture.OnClick := Pressed;
  Pill.Words.OnClick := Pressed;
  Real.OnEnter := @FocusMoved;
  Real.OnExit := @FocusMoved;
  Pill.Face.BringToFront;
end;

{ --- the folder --- }

procedure ShowFolder;
begin
  FolderText.Caption := MinimizePathName(WizardForm.DirEdit.Text, FolderText.Font, U(RightWide - 150));
end;

procedure ChangeFolder(Sender: TObject);
var
  Folder: String;
begin
  Folder := WizardForm.DirEdit.Text;
  if not BrowseForFolder(CustomMessage('ChooseFolder'), Folder, True) then Exit;
  if CompareText(ExtractFileName(RemoveBackslash(Folder)), 'Forge Studio') <> 0 then
    Folder := AddBackslash(Folder) + 'Forge Studio';
  WizardForm.DirEdit.Text := Folder;
  ShowFolder;
end;

{ The nearest folder that is already there. }
function Ground(const Folder: String): String;
var
  Above: String;
begin
  Result := RemoveBackslashUnlessRoot(Folder);
  while not DirExists(Result) do begin
    Above := ExtractFileDir(Result);
    if (Above = Result) or (Above = '') then Exit;
    Result := Above;
  end;
end;

{ What the hidden folder page would have found out, said before anything is copied. }
function FolderIsGood: Boolean;
var
  Trial: String;
  Free, Total: Int64;
begin
  Result := False;
  Trial := Ground(WizardForm.DirEdit.Text);
  if GetSpaceOnDisk64(Trial, Free, Total) and (Free div 1048576 < {#Megabytes}) then begin
    MsgBox(CustomMessage('NoRoom'), mbError, MB_OK);
    Exit;
  end;
  Trial := AddBackslash(Trial) + 'forge-studio-trial.tmp';
  if not SaveStringToFile(Trial, '', False) then begin
    MsgBox(CustomMessage('NoEntry'), mbError, MB_OK);
    Exit;
  end;
  DeleteFile(Trial);
  Result := True;
end;

{ --- the pages --- }

procedure Row(const Sheet: TWinControl; const Y: Integer; const Name, Size: String);
var
  Mark, Right: TNewStaticText;
begin
  Mark := Text(Sheet, '+', 18, Y - 3, 12, CardColour, $4F9A2E);
  Mark.Font.Style := [fsBold];
  Text(Sheet, Name, 44, Y, 10, CardColour, Ink);
  Right := Text(Sheet, Size, 0, Y + 1, 9, CardColour, Soft);
  Right.Left := U(RightWide - 20) - Right.Width;
end;

function Box(const Sheet: TWinControl; const Y: Integer; const Caption: String; const Checked: Boolean): TNewCheckBox;
begin
  Result := TNewCheckBox.Create(WizardForm);
  Result.Parent := Sheet;
  Result.SetBounds(U(2), U(Y), U(RightWide - 4), U(24));
  Result.Font.Size := 10;
  Result.Caption := Caption;
  Result.Checked := Checked;
end;

procedure MakePage;
var
  Sheet: TWinControl;
  Real: TNewButton;
begin
  Page := CreateCustomPage(wpWelcome, '', '');
  Sheet := Page.Surface;
  Picture(Sheet, 'list', 0, 0, RightWide, 144);
  Row(Sheet, 20, CustomMessage('PartApp'), '{#Megabytes} MB');
  Row(Sheet, 62, CustomMessage('PartServer'), CustomMessage('Included'));
  Row(Sheet, 104, CustomMessage('PartBlender'), CustomMessage('Later'));
  Picture(Sheet, 'folder', 0, 158, RightWide, 64);
  Text(Sheet, CustomMessage('Folder'), 18, 168, 9, CardColour, Soft);
  FolderText := Text(Sheet, '', 18, 190, 10, CardColour, Ink);
  Real := TNewButton.Create(WizardForm);
  Real.Parent := Sheet;
  Real.SetBounds(U(RightWide - 111), U(173), U(96), U(34));
  Real.Caption := CustomMessage('Change');
  Real.OnClick := @ChangeFolder;
  Dress(Change, Real, 'change', 96, 34, @ChangePressed);
  Desktop := Box(Sheet, 238, CustomMessage('DesktopTask'), GetPreviousData('desktopicon', '1') = '1');
  Terminal := Box(Sheet, 266, CustomMessage('PathTask'), GetPreviousData('addtopath', '0') = '1');
  Text(Sheet, CustomMessage('Licence'), 2, 300, 9, clWhite, Soft);
end;

procedure MakeProgress;
var
  Sheet: TWinControl;
begin
  Sheet := WizardForm.InstallingPage;
  WizardForm.ProgressGauge.Visible := False;
  Track := Block(Sheet, 0, 140, RightWide, 8, $E8E1E1);
  Fill := Block(Track, 0, 0, 0, 8, Ink);
  Walker := Picture(Sheet, 'walk0', 0, 89, WalkerWide, 51);
  WizardForm.StatusLabel.Anchors := [akLeft, akTop];
  Place(WizardForm.StatusLabel, 0, 162, RightWide, 22);
  WizardForm.StatusLabel.Font.Size := 10;
  WizardForm.FilenameLabel.Anchors := [akLeft, akTop];
  Place(WizardForm.FilenameLabel, 0, 186, RightWide, 20);
  WizardForm.FilenameLabel.Font.Color := Soft;
end;

procedure InitializeWizard;
var
  Tagline: TNewStaticText;
begin
  { A silent installation shows the usual progress window, if any. }
  if WizardSilent then Exit;
  Scale := PictureScale;
  WizardForm.Color := clWhite;
  WizardForm.ClientWidth := U(PageWide);
  WizardForm.ClientHeight := U(PageHigh);
  WizardForm.Position := poScreenCenter;

  Picture(WizardForm, 'card', 24, 24, 264, 512);
  Tagline := Text(WizardForm, CustomMessage('Tagline'), 40, 318, 10, CardColour, Soft);
  Tagline.Left := U(24) + (U(264) - Tagline.Width) div 2;
  Title := Text(WizardForm, '', RightAt - 2, 36, 24, clWhite, Ink);
  Title.Font.Name := 'Segoe UI Semibold';
  Words := Text(WizardForm, '', RightAt, 84, 10, clWhite, Soft);

  { Setup changes the size of its window once more when it opens. With these anchors nothing follows it. }
  { Setup's own pages stay whole, without their heads, at the place of ours. }
  WizardForm.OuterNotebook.Anchors := [akLeft, akTop];
  Place(WizardForm.OuterNotebook, RightAt, 128, RightWide, 320);
  WizardForm.MainPanel.Visible := False;
  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;
  WizardForm.InnerPage.Color := clWhite;
  WizardForm.InnerNotebook.Anchors := [akLeft, akTop];
  Place(WizardForm.InnerNotebook, 0, 0, RightWide, 320);
  WizardForm.BeveledLabel.Visible := False;
  WizardForm.WizardBitmapImage2.Visible := False;
  WizardForm.FinishedHeadingLabel.Visible := False;
  WizardForm.FinishedPage.Color := clWhite;
  WizardForm.FinishedLabel.Visible := False;
  WizardForm.RunList.Anchors := [akLeft, akTop];
  WizardForm.RunList.Font.Size := 10;

  WizardForm.BackButton.Anchors := [akLeft, akTop];
  Place(WizardForm.BackButton, PageWide + 40, 486, 118, 46);
  WizardForm.CancelButton.Anchors := [akLeft, akTop];
  Place(WizardForm.CancelButton, RightAt, 486, 118, 46);
  WizardForm.NextButton.Anchors := [akLeft, akTop];
  Place(WizardForm.NextButton, RightAt + RightWide - 158, 486, 158, 46);
  Dress(Quiet, WizardForm.CancelButton, 'quiet', 118, 46, @QuietPressed);
  Dress(Main, WizardForm.NextButton, 'main', 158, 46, @MainPressed);
  MakePage;
  MakeProgress;
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Name: String;
begin
  if WizardSilent then Exit;
  Name := 'Stopped';  { a page of Setup's own that asks something }
  if CurPageID = Page.ID then begin
    Name := 'Install';
    WizardForm.NextButton.Caption := CustomMessage('Install');
    ShowFolder;
  end else if CurPageID = wpInstalling then Name := 'Installing'
  else if CurPageID = wpFinished then Name := 'Done';
  Title.Caption := CustomMessage(Name);
  if Name = 'Stopped' then Words.Caption := WizardForm.PageDescriptionLabel.Caption
  else if (CurPageID = Page.ID) and IsAdminInstallMode then Words.Caption := CustomMessage('EveryoneWords')
  else Words.Caption := CustomMessage(Name + 'Words');
  if CurPageID = Page.ID then WizardForm.ActiveControl := WizardForm.NextButton;
  { Setup has just moved it to where its own text would end. }
  if CurPageID = wpFinished then Place(WizardForm.RunList, 0, 4, RightWide, 120);
  ShowAll;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
var
  Wide: Integer;
begin
  if WizardSilent or (MaxProgress <= 0) then Exit;
  Wide := Round(Track.Width * (1.0 * CurProgress / MaxProgress));
  if Wide = Fill.Width then Exit;
  Fill.Width := Wide;
  Walker.Left := Round((Track.Width - Walker.Width) * (1.0 * CurProgress / MaxProgress));
  Beat := Beat + 1;
  if Beat mod 4 = 0 then Load(Walker, 'walk' + IntToStr((Beat div 4) mod 2));
end;

{ Our page asks for all of this. }
function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := not WizardSilent and ((PageID = wpSelectDir) or (PageID = wpSelectTasks));
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if not WizardSilent and (CurPageID = Page.ID) then Result := FolderIsGood;
end;

function Wants(const Task: String): Boolean;
begin
  if WizardSilent then Result := WizardIsTaskSelected(Task)
  else if Task = 'desktopicon' then Result := Desktop.Checked
  else Result := Terminal.Checked;
end;

{ An update offers what was chosen the last time. }
procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  if WizardSilent then Exit;
  SetPreviousData(PreviousDataKey, 'desktopicon', IntToStr(Ord(Desktop.Checked)));
  SetPreviousData(PreviousDataKey, 'addtopath', IntToStr(Ord(Terminal.Checked)));
end;

{ --- PATH --- }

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
  if (CurStep = ssPostInstall) and Wants('addtopath') then SetPath(True);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then SetPath(False);
end;
