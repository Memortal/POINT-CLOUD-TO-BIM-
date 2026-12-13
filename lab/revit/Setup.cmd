@echo off
setlocal
set "TARGET=%APPDATA%\Autodesk\Revit\Addins\2027"
if not exist "%TARGET%\MEMO-C" mkdir "%TARGET%\MEMO-C"
if not exist "%~dp0Memo.dll" exit /b 1
copy /y "%~dp0Memo.dll" "%TARGET%\MEMO-C\Memo.dll" || exit /b 1
copy /y "%~dp0ApartmentC.addin" "%TARGET%\ApartmentC.addin" || exit /b 1
echo Start Revit 2027. Use Add-Ins ^> External Tools ^> MEMO Apartment C.
pause
