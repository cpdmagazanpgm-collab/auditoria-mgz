#define AppName "Auditoria Magazan"
#define AppPublisher "CPD Magazan"
#define AppExeName "AuditoriaMagazan.exe"

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{A6F0D376-9A7D-4B0B-8C1B-52A9E3C9F401}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppCopyright=Copyright (c) 2026 CPD Magazan. Todos os direitos reservados.
DefaultDirName={localappdata}\Programs\CPD Magazan\Auditoria Magazan
DefaultGroupName=Auditoria Magazan
UninstallDisplayName=Auditoria Magazan
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=..\dist
OutputBaseFilename=AuditoriaMagazan-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
SetupLogging=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos adicionais:"

[Files]
Source: "..\dist\AuditoriaMagazan\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Auditoria Magazan"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\Auditoria Magazan"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Abrir Auditoria Magazan"; Flags: postinstall nowait skipifsilent
