@echo off
title ROB-06 MQTT Broker
echo ====================================================
echo        ROB-06 KONVEYOR MQTT BROKER BASLATILIYOR
echo ====================================================
echo Broker IP: 10.31.165.32 (Port: 1883)
echo.
python "%~dp0start_mqtt_broker.py"
pause
