@echo off
setlocal
pushd "%~dp0"
if not defined CPUSIM_JAR set "CPUSIM_JAR=%LOCALAPPDATA%\Temp\rv16demo\cpu\CPUSim4.0.11\CPUSim-4.0.11.jar"
if not defined JAVA8_EXE for /d %%G in ("%LOCALAPPDATA%\Temp\rv16demo\java\zulu*") do set "JAVA8_EXE=%%G\bin\java.exe"
if not defined JAVA8_EXE set "JAVA8_EXE=java"
if not exist "%CPUSIM_JAR%" (
 echo Set CPUSIM_JAR to the CPU Sim 4 jar and JAVA8_EXE to Java 8 with JavaFX.
 pause
 exit /b 1
)
"%JAVA8_EXE%" -jar "%CPUSIM_JAR%" -m RV16.cpu -t common.a -c
popd
pause
