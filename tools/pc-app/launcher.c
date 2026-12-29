// 3decker-NX for Windows: the program that is double-clicked. It starts runtime\python\pythonw.exe on the window (files\tools\pc-app\window.pyw) beside it, with the files
// dropped on it as arguments. Built by make_package.py: gcc -O2 -municode -mwindows launcher.c icon.o
#ifndef UNICODE
#define UNICODE
#endif
#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>
#include <wchar.h>

static int say(void) {
    MessageBoxW(NULL, L"Faltan archivos del programa. Descomprime el .zip completo en una carpeta y ábrelo desde ahí.\n\n"
                      L"Parts of the program are missing. Unpack the whole .zip into a folder and open it from there.", L"3decker-NX", MB_ICONERROR);
    return 1;
}

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int show) {
    (void)h; (void)p; (void)show;
    enum { N = 32768 };
    wchar_t *dir = calloc(N, sizeof *dir), *py = calloc(N, sizeof *py), *app = calloc(N, sizeof *app), *cmd = calloc(2 * N, sizeof *cmd);
    if (!dir || !py || !app || !cmd) return 1;
    DWORD n = GetModuleFileNameW(NULL, dir, N);
    if (!n || n >= N) return say();
    wchar_t *cut = wcsrchr(dir, L'\\'); if (!cut) return say(); *cut = 0;
    if (_snwprintf(py, N - 1, L"%ls\\runtime\\python\\pythonw.exe", dir) < 0 || _snwprintf(app, N - 1, L"%ls\\files\\tools\\pc-app\\window.pyw", dir) < 0) return say();
    if (GetFileAttributesW(py) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(app) == INVALID_FILE_ATTRIBUTES) return say();
    // -I: the Python here reads nothing of another Python on this PC (PYTHONHOME, PYTHONPATH, the user's packages); -B: writes nothing beside the program
    if (_snwprintf(cmd, 2 * N - 1, L"\"%ls\" -I -B -X utf8 \"%ls\" %ls", py, app, args ? args : L"") < 0) return say();
    STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi;
    if (!CreateProcessW(py, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) return say();
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return 0;
}
