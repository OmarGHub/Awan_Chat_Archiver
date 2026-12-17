; Awan Chat Archiver - setup file (Inno Setup 6), setup.iss 1.3.0. Built by build/build.py:
;   ISCC /DAppVer=… /DSrcDir=… /DOutDir=… /DOutName=… /DTermsAr=… /DTermsEn=… /DTermsMsgs=… [/DIconFile=…] setup.iss
;
; Asks once whether to install for this Windows user only (default, no administrator rights,
; %LOCALAPPDATA%\Programs\Awan\Awan_Chat_Archiver) or for all users (administrator rights,
; Program Files\Awan\Awan_Chat_Archiver). Settings live in %APPDATA%\Awan\Awan_Chat_Archiver and
; are never touched by updates or uninstalling.
;
; Agreement page: the «Before you start» text of terms.py, in the setup language, as in the other
; Awan apps: one tick box instead of accept/decline, enabled only after scrolling to the end of the
; text; then the acceptance is recorded so the program does not ask again at first start.

#define AppGuid "{{6F2B8C1E-4D7A-4E59-9B3C-A17E52D0C9F4}"
#define ExeName "Awan_Chat_Archiver"
#define TitleAr "أوان - أرشفة المحادثات"
#define TitleEn "Awan Chat Archiver"
#define FullName TitleAr + " (" + TitleEn + ")"

[Setup]
AppId={#AppGuid}
AppName={#FullName}
AppVersion={#AppVer}
AppVerName={#TitleEn} {#AppVer}
AppPublisher=OMAR A ALHWAIRTH
AppPublisherURL=https://github.com/OmarGHub/Awan_Chat_Archiver
AppCopyright=© 2026 OMAR A ALHWAIRTH - GPL-3.0-or-later
VersionInfoVersion={#AppVer}
VersionInfoProductName={#TitleEn}
UninstallDisplayName={#FullName}
UninstallDisplayIcon={app}\{#ExeName}.exe
DefaultDirName={autopf}\Awan\{#ExeName}
DisableDirPage=auto
DefaultGroupName=Awan
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=yes
LanguageDetectionMethod=uilanguage
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir={#OutDir}
OutputBaseFilename={#OutName}
#ifdef IconFile
SetupIconFile={#IconFile}
#endif

[Languages]
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"; LicenseFile: "{#TermsAr}"
Name: "en"; MessagesFile: "compiler:Default.isl"; LicenseFile: "{#TermsEn}"

; the tick box and hint texts of terms.py (TermsCheck, TermsScroll), written by build.py
#include TermsMsgs

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; files of the previous version: removed before copying the new one, so no old library stays behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SrcDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; no AppUserModelID: the program sets none, so Windows joins its window to these shortcuts by the exe's path
Name: "{group}\{#FullName}"; Filename: "{app}\{#ExeName}.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#FullName}"; Filename: "{app}\{#ExeName}.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; the setup language becomes the window language at first start (a language chosen before is kept)
Filename: "{app}\{#ExeName}_Console.exe"; Parameters: "--install-lang {language}"; Flags: runhidden waituntilterminated runasoriginaluser
; accepted here, so not asked again at first start (a silent install shows no page, so records nothing)
Filename: "{app}\{#ExeName}_Console.exe"; Parameters: "--accept-terms setup"; Flags: runhidden waituntilterminated runasoriginaluser; Check: not WizardSilent
Filename: "{app}\{#ExeName}.exe"; Description: "{cm:LaunchProgram,{#TitleEn}}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
{ Agreement page: a tick box «I have read and understood the above, and I accept it» instead of the
  accept/decline choices, as in the program. The box is enabled only after scrolling to the end of
  the text. The original choices are hidden and follow the box (so "Next" is enabled the usual way). }
type
  TScrollInfo = record
    cbSize: Cardinal;
    fMask: Cardinal;
    nMin: Integer;
    nMax: Integer;
    nPage: Cardinal;
    nPos: Integer;
    nTrackPos: Integer;
  end;

function GetScrollInfo(hWnd: HWND; BarFlag: Integer; var ScrollInfo: TScrollInfo): BOOL;
  external 'GetScrollInfo@user32.dll stdcall';
function SetTimer(hWnd: HWND; nIDEvent, uElapse: LongWord; lpTimerFunc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd: HWND; uIDEvent: LongWord): BOOL;
  external 'KillTimer@user32.dll stdcall';

const
  SB_VERT = 1;
  SIF_ALL = $17;

var
  TermsCheck: TNewCheckBox;
  ScrollTimer: LongWord;

function TermsReadToEnd: Boolean;
var
  Info: TScrollInfo;
begin
  Info.cbSize := 28;
  Info.fMask := SIF_ALL;
  { no scroll bar (the whole text is visible) counts as read }
  if not GetScrollInfo(WizardForm.LicenseMemo.Handle, SB_VERT, Info) then
    Result := True
  else
    Result := (Info.nMax <= Integer(Info.nPage)) or (Info.nPos + Integer(Info.nPage) >= Info.nMax);
end;

procedure ScrollTimerProc(H: LongWord; Msg: LongWord; IdEvent: LongWord; Time: LongWord);
begin
  if (TermsCheck <> nil) and not TermsCheck.Enabled and TermsReadToEnd then
  begin
    TermsCheck.Enabled := True;
    KillTimer(0, ScrollTimer);
    ScrollTimer := 0;
  end;
end;

procedure TermsCheckClick(Sender: TObject);
begin
  WizardForm.LicenseAcceptedRadio.Checked := TermsCheck.Checked;
  WizardForm.LicenseNotAcceptedRadio.Checked := not TermsCheck.Checked;
end;

procedure InitializeWizard;
begin
  TermsCheck := TNewCheckBox.Create(WizardForm);
  TermsCheck.Parent := WizardForm.LicensePage;
  TermsCheck.Left := WizardForm.LicenseAcceptedRadio.Left;
  TermsCheck.Top := WizardForm.LicenseAcceptedRadio.Top;
  TermsCheck.Width := WizardForm.LicenseAcceptedRadio.Width;
  TermsCheck.Height := WizardForm.LicenseAcceptedRadio.Height;
  TermsCheck.Caption := CustomMessage('TermsCheck');
  TermsCheck.Enabled := False;
  TermsCheck.OnClick := @TermsCheckClick;
  WizardForm.LicenseAcceptedRadio.Visible := False;
  WizardForm.LicenseNotAcceptedRadio.Visible := False;
  WizardForm.LicenseLabel1.Caption := CustomMessage('TermsScroll');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpLicense) and not TermsCheck.Enabled and (ScrollTimer = 0) then
    ScrollTimer := SetTimer(0, 0, 200, CreateCallback(@ScrollTimerProc));
end;

procedure DeinitializeSetup;
begin
  if ScrollTimer <> 0 then
    KillTimer(0, ScrollTimer);
end;
