#!/bin/sh
set -eu
cd /opt/yajarvis-tts
get(){
  curl --proto '=https' -fsSL --retry 2 --max-time 300 --limit-rate 10M "$1" -o "$2.tmp"
  if [ -n "${3:-}" ]; then echo "$3  $2.tmp" | sha256sum -c -; fi
  mv "$2.tmp" "$2"
}
ov=https://huggingface.co/Hinotsuba/OpenVoice-ONNX-v2/resolve/74104c72661cc678d7ef1b743f05321d1756a5b4
get "$ov/tone_extract.onnx" tone_extract.onnx e91c2cb696e199d2519ed8b62ca6e3c8e42cb99ca13955dd6e188051486e681c
get "$ov/tone_color.onnx" tone_color.onnx 896195b84b0cb87a828bb8cab06577e9c024356bc9727b1a8f4174154bc0affa
for voice in dmitri irina; do
  base=https://huggingface.co/rhasspy/piper-voices/resolve/6992629d6fdfcf57cbf19cae34e747a532a390f6/ru/ru_RU/$voice/medium/ru_RU-$voice-medium.onnx
  case $voice in
    dmitri) hash=9ed9941bac7373f2ec1be36627e0e71a349a59ca5522d4363fd50701db05193a;;
    irina) hash=4b728cb782e535c3042df35a7f29c08a720e72ceb3ad681d5bc786db4011fadd;;
  esac
  get "$base.json" "$voice.onnx.json"
  get "$base" "$voice.onnx" "$hash"
done
