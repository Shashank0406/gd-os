using System.Runtime.InteropServices;
using System.Text;

namespace GdOs.Agent;

internal sealed class WindowsPlayScreen : IPlayScreen
{
    private bool _opened;

    public void EnsureOpen(string url)
    {
        if (_opened)
        {
            return;
        }
        if (!OperatingSystem.IsWindows())
        {
            throw new PlatformNotSupportedException("The play client runs on Windows.");
        }
        if (!PlayUrl.TryParse(url, out var pc))
        {
            throw new InvalidOperationException("The play link is missing this PC's identity.");
        }
        _opened = true;
        var thread = new Thread(() =>
        {
            if (PlayHost.CanOpen())
            {
                try
                {
                    PlayHost.Run(url);
                    return;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine(ex.Message);
                }
            }
            PlayWindow.Run(pc);
        })
        {
            IsBackground = true,
            Name = "gdos-play-client",
        };
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
    }

    private sealed class PlayWindow
    {
        private const int IdSignIn = 101;
        private const int IdSignOut = 102;
        private const int IdLock = 106;
        private const int IdCreateAccount = 103;
        private const int IdRegister = 104;
        private const int IdBackToSignIn = 105;
        private const int IdHome = 201;
        private const int IdGames = 202;
        private const int IdApps = 203;
        private const int IdSearch = 204;
        private const int IdTile = 300;
        private const uint WmAppRefresh = 0x8000 + 40;

        private readonly PlayIdentity _pc;
        private readonly PlayClientApi _api;
        private readonly Native.WndProc _proc;
        private readonly HttpClient _http = CafeHttp.CreateClient();
        private IntPtr _hwnd;
        private IntPtr _displayName;
        private IntPtr _email;
        private IntPtr _mobile;
        private IntPtr _user;
        private IntPtr _pass;
        private IntPtr _signIn;
        private IntPtr _createAccount;
        private IntPtr _register;
        private IntPtr _backToSignIn;
        private IntPtr _signOut;
        private IntPtr _lock;
        private IntPtr _home;
        private IntPtr _games;
        private IntPtr _apps;
        private IntPtr _searchBox;
        private string _search = "";
        private readonly List<IntPtr> _tiles = new();
        private string _tileKey = "";
        private PlayViewSnapshot? _view;
        private string _token = "";
        private string _name = "";
        private string _nav = "home";
        private string? _error;
        private bool _busy;
        private bool _registering;
        private IReadOnlyList<PlayTile> _catalog = Array.Empty<PlayTile>();
        private HashSet<int> _warningSeen = new();
        private string? _warning;

        private PlayWindow(PlayIdentity pc)
        {
            _pc = pc;
            _api = new PlayClientApi(_http, pc);
            _proc = WindowProc;
        }

        public static void Run(PlayIdentity pc)
        {
            new PlayWindow(pc).Loop();
        }

        private void Loop()
        {
            var instance = Native.GetModuleHandle(null);
            var klass = new Native.WNDCLASS
            {
                lpfnWndProc = _proc,
                hInstance = instance,
                hbrBackground = Native.CreateSolidBrush(0x000E0C0B),
                lpszClassName = "GdOsPlayClient",
            };
            Native.RegisterClass(ref klass);
            var width = Native.GetSystemMetrics(0);
            var height = Native.GetSystemMetrics(1);
            _hwnd = Native.CreateWindowEx(
                Native.WS_EX_TOOLWINDOW,
                klass.lpszClassName,
                "Gamers District",
                Native.WS_POPUP | Native.WS_VISIBLE,
                0,
                0,
                width,
                height,
                IntPtr.Zero,
                IntPtr.Zero,
                instance,
                IntPtr.Zero);
            BuildControls(instance, width, height);
            Native.SetTimer(_hwnd, new IntPtr(1), 3000, IntPtr.Zero);
            Poll();
            Layout();
            while (Native.GetMessage(out var message, IntPtr.Zero, 0, 0) > 0)
            {
                Native.TranslateMessage(ref message);
                Native.DispatchMessage(ref message);
            }
        }

        private void BuildControls(IntPtr instance, int width, int height)
        {
            var cx = Math.Max(320, width / 4);
            var left = (width - cx) / 2;
            var top = height / 2 - 120;
            _displayName = Edit(instance, left, top - 144, cx, 36);
            _email = Edit(instance, left, top - 96, cx, 36);
            _mobile = Edit(instance, left, top - 48, cx, 36);
            _user = Edit(instance, left, top, cx, 36);
            _pass = Edit(instance, left, top + 48, cx, 36, password: true);
            _signIn = Button(instance, IdSignIn, "Sign in", left, top + 100, cx, 40);
            _createAccount = Button(instance, IdCreateAccount, "Create account", left, top + 148, cx, 36);
            _register = Button(instance, IdRegister, "Create account", left, top + 100, cx, 40);
            _backToSignIn = Button(instance, IdBackToSignIn, "I already have an account", left, top + 148, cx, 36);
            _signOut = Button(instance, IdSignOut, "Sign out", width - 140, 24, 116, 36);
            _lock = Button(instance, IdLock, "Lock PC", width - 268, 24, 116, 36);
            _home = Button(instance, IdHome, "Home", 24, 120, 140, 36);
            _games = Button(instance, IdGames, "Games", 24, 164, 140, 36);
            _apps = Button(instance, IdApps, "Apps", 24, 208, 140, 36);
            _searchBox = Edit(instance, 200, 64, 280, 28, controlId: IdSearch);
        }

        private IntPtr Edit(IntPtr instance, int x, int y, int w, int h, bool password = false, int controlId = 0)
        {
            var extra = Native.ES_AUTOHSCROLL | (password ? Native.ES_PASSWORD : 0);
            return Native.CreateWindowEx(
                Native.WS_EX_CLIENTEDGE,
                "EDIT",
                "",
                Native.WS_CHILD | Native.WS_VISIBLE | extra,
                x,
                y,
                w,
                h,
                _hwnd,
                new IntPtr(controlId),
                instance,
                IntPtr.Zero);
        }

        private IntPtr Button(IntPtr instance, int id, string text, int x, int y, int w, int h)
        {
            return Native.CreateWindowEx(
                0,
                "BUTTON",
                text,
                Native.WS_CHILD | Native.WS_VISIBLE | Native.BS_PUSHBUTTON | Native.BS_MULTILINE,
                x,
                y,
                w,
                h,
                _hwnd,
                new IntPtr(id),
                instance,
                IntPtr.Zero);
        }

        private IntPtr WindowProc(IntPtr hwnd, uint message, IntPtr wParam, IntPtr lParam)
        {
            if (message == Native.WM_CLOSE)
            {
                return IntPtr.Zero;
            }
            if (message == Native.WM_TIMER)
            {
                Poll();
                return IntPtr.Zero;
            }
            if (message == WmAppRefresh)
            {
                Layout();
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                return IntPtr.Zero;
            }
            if (message == Native.WM_PAINT)
            {
                Paint(hwnd);
                return IntPtr.Zero;
            }
            if (message == Native.WM_COMMAND && Native.HiWord(wParam) == Native.EN_CHANGE && Native.LoWord(wParam) == IdSearch)
            {
                _search = TextOf(_searchBox);
                Layout();
                return IntPtr.Zero;
            }
            if (message == Native.WM_COMMAND && Native.HiWord(wParam) == Native.BN_CLICKED)
            {
                OnClick(Native.LoWord(wParam));
                return IntPtr.Zero;
            }
            return Native.DefWindowProc(hwnd, message, wParam, lParam);
        }

        private void Paint(IntPtr hwnd)
        {
            var ps = new Native.PAINTSTRUCT();
            var dc = Native.BeginPaint(hwnd, out ps);
            Native.SetBkMode(dc, 1);
            Native.SetTextColor(dc, 0x00FBF6F3);
            var state = Current();
            var width = Native.GetSystemMetrics(0);
            var height = Native.GetSystemMetrics(1);
            var brandY = state.Screen == "login" && _registering ? height / 2 - 340 : height / 2 - 200;
            Native.TextOut(dc, width / 2 - 16, brandY, "GD", 2);
            Native.TextOut(dc, width / 2 - 70, brandY + 32, "Gamers District", 15);
            if (state.Screen == "login")
            {
                var heading = _view?.PlayerLocked == true
                    ? (_view.HolderUsername ?? "PC locked")
                    : _registering ? "Create your GD account" : "Sign in with your GD account";
                var headingY = _registering ? height / 2 - 280 : height / 2 - 140;
                Native.TextOut(dc, width / 2 - heading.Length * 3, headingY, heading, heading.Length);
            }
            else if (state.Screen == "recharge")
            {
                var line = $"{state.PlayerName}, this GD account has no PC time.";
                Native.TextOut(dc, 80, height / 2 - 40, line, line.Length);
                Native.TextOut(dc, 80, height / 2 - 12, "Pay at the desk. This screen unlocks when time is added.", 56);
            }
            else
            {
                var heading = PlayCatalog.HeadingFor(state.Nav);
                Native.TextOut(dc, 200, 28, heading, heading.Length);
                var remain = PlayCatalog.FormatRemain(state.RemainingSeconds);
                Native.TextOut(dc, width - 280, 28, remain, remain.Length);
                Native.TextOut(dc, width - 280, 52, state.PlayerName, state.PlayerName.Length);
                var hud = PlayHud.Lines(state);
                for (var i = 0; i < hud.Count; i++)
                {
                    Native.TextOut(dc, width - 280, 76 + i * 18, hud[i], hud[i].Length);
                }
                if (!string.IsNullOrWhiteSpace(_warning))
                {
                    Native.SetTextColor(dc, 0x0055AAFF);
                    Native.TextOut(dc, 200, 60, _warning, _warning.Length);
                    Native.SetTextColor(dc, 0x00FBF6F3);
                }
            }
            Native.TextOut(dc, width / 2 - 20, height - 48, state.Station, state.Station.Length);
            if (!string.IsNullOrWhiteSpace(state.Error))
            {
                Native.TextOut(dc, 80, height - 80, state.Error, state.Error.Length);
            }
            Native.EndPaint(hwnd, ref ps);
        }

        private void OnClick(int id)
        {
            if (id == IdHome)
            {
                _nav = "home";
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                Layout();
                return;
            }
            if (id == IdGames)
            {
                _nav = "games";
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                Layout();
                return;
            }
            if (id == IdApps)
            {
                _nav = "apps";
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                Layout();
                return;
            }
            if (id == IdSignOut)
            {
                SignOut();
                return;
            }
            if (id == IdLock)
            {
                LockPc();
                return;
            }
            if (id == IdSignIn)
            {
                SignIn();
                return;
            }
            if (id == IdCreateAccount)
            {
                _registering = true;
                _error = null;
                Layout();
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                return;
            }
            if (id == IdBackToSignIn)
            {
                _registering = false;
                _error = null;
                Layout();
                Native.InvalidateRect(_hwnd, IntPtr.Zero, true);
                return;
            }
            if (id == IdRegister)
            {
                Register();
                return;
            }
            if (id >= IdTile)
            {
                var tiles = Current().Tiles;
                var index = id - IdTile;
                if (index >= 0 && index < tiles.Count && tiles[index].Installed)
                {
                    Launch(tiles[index].Id);
                }
            }
        }

        private void LockPc()
        {
            if (_busy || string.IsNullOrWhiteSpace(_token))
            {
                return;
            }
            var token = _token;
            _busy = true;
            Task.Run(async () =>
            {
                try
                {
                    _view = await _api.LockAsync(token, CancellationToken.None);
                    _token = "";
                    _error = null;
                    _registering = false;
                }
                catch (Exception ex)
                {
                    _error = ex.Message;
                }
                finally
                {
                    _busy = false;
                    Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
                }
            });
        }

        private void SignOut()
        {
            if (_busy)
            {
                return;
            }
            var token = _token;
            _busy = true;
            Task.Run(async () =>
            {
                try
                {
                    if (!string.IsNullOrWhiteSpace(token))
                    {
                        _view = await _api.LogoutAsync(token, CancellationToken.None);
                    }
                    _token = "";
                    _name = "";
                    _error = null;
                    _registering = false;
                }
                catch (Exception ex)
                {
                    _error = ex.Message;
                }
                finally
                {
                    _busy = false;
                    Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
                }
            });
        }

        private void SignIn()
        {
            if (_busy)
            {
                return;
            }
            var username = _view?.PlayerLocked == true
                ? (_view.HolderUsername ?? "")
                : TextOf(_user);
            var password = TextOf(_pass);
            if (string.IsNullOrWhiteSpace(username) || string.IsNullOrWhiteSpace(password))
            {
                return;
            }
            _busy = true;
            Task.Run(async () =>
            {
                try
                {
                    var (token, name) = await _api.LoginAsync(username, password, CancellationToken.None);
                    var view = _view?.PlayerLocked == true
                        ? await _api.UnlockAsync(token, CancellationToken.None)
                        : await _api.ClaimAsync(token, CancellationToken.None);
                    _token = token;
                    _name = name;
                    _view = view;
                    _error = null;
                    _registering = false;
                }
                catch (Exception ex)
                {
                    _error = ex.Message;
                }
                finally
                {
                    _busy = false;
                    Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
                }
            });
        }

        private void Register()
        {
            if (_busy)
            {
                return;
            }
            var displayName = TextOf(_displayName);
            var email = TextOf(_email);
            var mobile = TextOf(_mobile);
            var username = TextOf(_user);
            var password = TextOf(_pass);
            if (string.IsNullOrWhiteSpace(displayName) || string.IsNullOrWhiteSpace(email) || string.IsNullOrWhiteSpace(mobile) || string.IsNullOrWhiteSpace(username) || string.IsNullOrWhiteSpace(password))
            {
                return;
            }
            _busy = true;
            Task.Run(async () =>
            {
                try
                {
                    var (token, name) = await _api.RegisterAsync(username, password, displayName, mobile, email, CancellationToken.None);
                    var view = await _api.ClaimAsync(token, CancellationToken.None);
                    _token = token;
                    _name = name;
                    _view = view;
                    _error = null;
                    _registering = false;
                }
                catch (Exception ex)
                {
                    _error = ex.Message;
                }
                finally
                {
                    _busy = false;
                    Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
                }
            });
        }

        private void Launch(string app)
        {
            if (_busy || string.IsNullOrWhiteSpace(_token))
            {
                return;
            }
            _busy = true;
            Task.Run(async () =>
            {
                try
                {
                    _view = await _api.LaunchAsync(_token, app, CancellationToken.None);
                    _error = null;
                }
                catch (Exception ex)
                {
                    _error = ex.Message;
                }
                finally
                {
                    _busy = false;
                    Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
                }
            });
        }

        private void Poll()
        {
            Task.Run(async () =>
            {
                try
                {
                    _view = await _api.StatusAsync(CancellationToken.None);
                    if (_view is { Desired: "LOCK", PlayerLoggedIn: false } && !string.IsNullOrWhiteSpace(_token))
                    {
                        _token = "";
                        _name = "";
                        _registering = false;
                    }
                    if (_view?.PlayerLocked == true)
                    {
                        _token = "";
                        _registering = false;
                    }
                    if (_error == "The café server is unreachable.")
                    {
                        _error = null;
                    }
                }
                catch
                {
                    _error = "The café server is unreachable.";
                }
                try
                {
                    _catalog = await _api.CatalogAsync(CancellationToken.None);
                }
                catch
                {
                }
                Native.PostMessage(_hwnd, WmAppRefresh, IntPtr.Zero, IntPtr.Zero);
            });
        }

        private void Layout()
        {
            var state = Current();
            var tick = PlayCatalog.NextTimeWarning(state.RemainingSeconds, state.Screen == "home", _warningSeen);
            _warningSeen = new HashSet<int>(tick.Seen);
            if (tick.Replace)
            {
                _warning = tick.Text;
            }
            var login = state.Screen == "login";
            var home = state.Screen == "home";
            Show(_displayName, login && _registering);
            Show(_email, login && _registering);
            Show(_mobile, login && _registering);
            Show(_user, login && _view?.PlayerLocked != true);
            Show(_pass, login);
            Show(_signIn, login && !_registering);
            var locked = _view?.PlayerLocked == true;
            Show(_createAccount, login && !_registering && !locked);
            Show(_register, login && _registering && !locked);
            Show(_backToSignIn, login && _registering && !locked);
            Show(_signOut, !login);
            Show(_lock, home);
            Show(_home, home);
            Show(_games, home);
            Show(_apps, home);
            Show(_searchBox, home);
            var key = home
                ? state.Nav + ":" + _search + ":" + string.Join(",", state.Tiles.Select(tile => tile.Installed ? tile.Id : tile.Id + "!"))
                : "";
            if (key == _tileKey)
            {
                return;
            }
            foreach (var tile in _tiles)
            {
                Native.DestroyWindow(tile);
            }
            _tiles.Clear();
            _tileKey = key;
            if (!home)
            {
                return;
            }
            var instance = Native.GetModuleHandle(null);
            var width = Native.GetSystemMetrics(0);
            var col = 0;
            var row = 0;
            foreach (var tile in state.Tiles)
            {
                var x = 200 + col * 220;
                var y = 100 + row * 140;
                if (x + 200 > width)
                {
                    col = 0;
                    row++;
                    x = 200;
                    y = 100 + row * 140;
                }
                var label = tile.Installed ? $"{tile.Name}\n{tile.Blurb}" : $"{tile.Name}\nNot installed";
                var button = Button(instance, IdTile + _tiles.Count, label, x, y, 200, 120);
                _tiles.Add(button);
                col++;
            }
        }

        private PlayClientState Current()
        {
            return PlayClientState.Build(_view, !string.IsNullOrWhiteSpace(_token), _name, _nav, _error, _catalog, _search);
        }

        private static void Show(IntPtr hwnd, bool visible)
        {
            Native.ShowWindow(hwnd, visible ? Native.SW_SHOW : Native.SW_HIDE);
        }

        private static string TextOf(IntPtr hwnd)
        {
            var length = Native.GetWindowTextLength(hwnd);
            var buffer = new StringBuilder(length + 1);
            Native.GetWindowText(hwnd, buffer, buffer.Capacity);
            return buffer.ToString();
        }
    }

    private static class Native
    {
        public const int WS_POPUP = unchecked((int)0x80000000);
        public const int WS_VISIBLE = 0x10000000;
        public const int WS_CHILD = 0x40000000;
        public const int WS_EX_TOOLWINDOW = 0x00000080;
        public const int WS_EX_CLIENTEDGE = 0x00000200;
        public const int ES_PASSWORD = 0x0020;
        public const int ES_AUTOHSCROLL = 0x0080;
        public const int BS_PUSHBUTTON = 0;
        public const int BS_MULTILINE = 0x00002000;
        public const int SW_HIDE = 0;
        public const int SW_SHOW = 5;
        public const uint WM_CLOSE = 0x0010;
        public const uint WM_PAINT = 0x000F;
        public const uint WM_COMMAND = 0x0111;
        public const uint WM_TIMER = 0x0113;
        public const int BN_CLICKED = 0;
        public const int EN_CHANGE = 0x0300;

        public delegate IntPtr WndProc(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);

        public static int LoWord(IntPtr value) => (int)((long)value & 0xFFFF);
        public static int HiWord(IntPtr value) => (int)(((long)value >> 16) & 0xFFFF);

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        public struct WNDCLASS
        {
            public uint style;
            public WndProc? lpfnWndProc;
            public int cbClsExtra;
            public int cbWndExtra;
            public IntPtr hInstance;
            public IntPtr hIcon;
            public IntPtr hCursor;
            public IntPtr hbrBackground;
            public string? lpszMenuName;
            public string lpszClassName;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct MSG
        {
            public IntPtr hwnd;
            public uint message;
            public IntPtr wParam;
            public IntPtr lParam;
            public uint time;
            public int ptX;
            public int ptY;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct RECT
        {
            public int left;
            public int top;
            public int right;
            public int bottom;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct PAINTSTRUCT
        {
            public IntPtr hdc;
            public int fErase;
            public RECT rcPaint;
            public int fRestore;
            public int fIncUpdate;
            [MarshalAs(UnmanagedType.ByValArray, SizeConst = 32)]
            public byte[] rgbReserved;
        }

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern ushort RegisterClass(ref WNDCLASS lpWndClass);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern IntPtr CreateWindowEx(
            int dwExStyle,
            string lpClassName,
            string lpWindowName,
            int dwStyle,
            int x,
            int y,
            int nWidth,
            int nHeight,
            IntPtr hWndParent,
            IntPtr hMenu,
            IntPtr hInstance,
            IntPtr lpParam);

        [DllImport("user32.dll")]
        public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

        [DllImport("user32.dll")]
        public static extern bool DestroyWindow(IntPtr hWnd);

        [DllImport("user32.dll")]
        public static extern bool InvalidateRect(IntPtr hWnd, IntPtr lpRect, bool bErase);

        [DllImport("user32.dll")]
        public static extern IntPtr SetTimer(IntPtr hWnd, IntPtr nIDEvent, uint uElapse, IntPtr lpTimerFunc);

        [DllImport("user32.dll")]
        public static extern int GetMessage(out MSG lpMsg, IntPtr hWnd, uint wMsgFilterMin, uint wMsgFilterMax);

        [DllImport("user32.dll")]
        public static extern bool TranslateMessage(ref MSG lpMsg);

        [DllImport("user32.dll")]
        public static extern IntPtr DispatchMessage(ref MSG lpMsg);

        [DllImport("user32.dll")]
        public static extern IntPtr DefWindowProc(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);

        [DllImport("user32.dll")]
        public static extern bool PostMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);

        [DllImport("user32.dll")]
        public static extern int GetSystemMetrics(int nIndex);

        [DllImport("user32.dll")]
        public static extern IntPtr BeginPaint(IntPtr hWnd, out PAINTSTRUCT lpPaint);

        [DllImport("user32.dll")]
        public static extern bool EndPaint(IntPtr hWnd, ref PAINTSTRUCT lpPaint);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowTextLength(IntPtr hWnd);

        [DllImport("gdi32.dll")]
        public static extern IntPtr CreateSolidBrush(uint color);

        [DllImport("gdi32.dll", CharSet = CharSet.Unicode)]
        public static extern bool TextOut(IntPtr hdc, int x, int y, string lpString, int c);

        [DllImport("gdi32.dll")]
        public static extern int SetBkMode(IntPtr hdc, int mode);

        [DllImport("gdi32.dll")]
        public static extern uint SetTextColor(IntPtr hdc, uint color);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        public static extern IntPtr GetModuleHandle(string? lpModuleName);
    }
}
