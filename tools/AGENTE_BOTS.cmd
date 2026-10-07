@echo off
chcp 65001 >nul
title Agente de bots SINAC OS - HUS
cd /d %~dp0..
echo ============================================
echo   AGENTE DE BOTS SINAC OS (PC del HUS)
echo   Usa la misma URL y token del agente de lotes.
echo   Sesion normal, sin administrador. Deje esta ventana abierta
echo   mientras use los bots. Tambien sube los Excel de respuestas
echo   de Radicar en portales. Ayuda: tools\README_AGENTE_BOTS.md
echo ============================================
py tools\agente_bots_hus.py %*
pause
