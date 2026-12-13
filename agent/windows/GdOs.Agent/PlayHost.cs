using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace GdOs.Agent;

internal static class PlayHost
{
    public static bool CanOpen()
    {
        if (!OperatingSystem.IsWindows())
        {
            return false;
        }
        try
        {
            return !string.IsNullOrWhiteSpace(CoreWebView2Environment.GetAvailableBrowserVersionString());
        }
        catch
        {
            return false;
        }
    }

    public static void Run(string url)
    {
        Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new PlayForm(url));
    }

    private sealed class PlayForm : Form
    {
        private readonly string _url;
        private readonly WebView2 _view = new() { Dock = DockStyle.Fill };

        public PlayForm(string url)
        {
            _url = url;
            Text = "Gamers District";
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            Bounds = Screen.PrimaryScreen?.Bounds ?? new Rectangle(0, 0, 1920, 1080);
            ShowInTaskbar = false;
            BackColor = Color.FromArgb(7, 8, 12);
            Controls.Add(_view);
            Load += async (_, _) => await OpenAsync();
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            e.Cancel = true;
        }

        private async Task OpenAsync()
        {
            var folder = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "GamersDistrict",
                "play");
            Directory.CreateDirectory(folder);
            var environment = await CoreWebView2Environment.CreateAsync(null, folder);
            await _view.EnsureCoreWebView2Async(environment);
            var core = _view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.NavigationStarting += (_, args) =>
            {
                if (!Allowed(args.Uri))
                {
                    args.Cancel = true;
                }
            };
            core.NewWindowRequested += (_, args) => args.Handled = true;
            core.NavigationCompleted += (_, args) =>
            {
                if (!args.IsSuccess)
                {
                    _view.NavigateToString(
                        "<html><body style='margin:0;background:#07080c;color:#f5f7fb;font-family:Segoe UI,sans-serif;display:grid;place-items:center;height:100vh'>" +
                        "<div style='text-align:center'><h1>Gamers District</h1><p>The café server is unreachable.</p>" +
                        "<p><a style='color:#7eb6ea' href='" + _url + "'>Try again</a></p></div></body></html>");
                }
            };
            _view.Source = new Uri(_url);
            Activate();
            _view.Focus();
        }

        private bool Allowed(string target)
        {
            if (!Uri.TryCreate(target, UriKind.Absolute, out var uri))
            {
                return false;
            }
            if (uri.Scheme == "about" || uri.Scheme == "data")
            {
                return true;
            }
            var home = new Uri(_url);
            return uri.Scheme == home.Scheme && uri.Host == home.Host && uri.Port == home.Port;
        }
    }
}
