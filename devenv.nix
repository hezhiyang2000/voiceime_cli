{ pkgs, lib, config, inputs, ... }:

{
  # https://devenv.sh/basics/
  env.GREET = "devenv";

  # https://devenv.sh/languages/
  languages.python.enable = true;
  languages.python.version = "3.14";
  languages.python.uv.enable = true;
  # languages.python.venv.enable = true;

  # 额外工具与本地构建依赖
  packages = [
    pkgs.portaudio
    pkgs.gcc
    pkgs.pkg-config
  ];
}
