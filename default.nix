{ pkgs ? import <nixpkgs> {} }:

pkgs.python311Packages.buildPythonApplication {
  pname = "voiceime-cli";
  version = "0.1.0";
  src = ./.;
  format = "pyproject";

  propagatedBuildInputs = with pkgs.python311Packages; [
    pyaudio
    requests
    openai
    platformdirs
  ];

  nativeBuildInputs = [
    pkgs.portaudio
  ];

  pythonImportsCheck = [ "voiceime_cli" ];
}
