// Instalar.exe: pide la ISO y la carpeta, saca los archivos del port que lleva dentro (paquete.zip) y lanza instalar.ps1.
// Aqui no va nada del juego. Se compila con compilar.ps1, con el C# que trae Windows.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;

class Programa : Application
{
    [STAThread]
    static int Main(string[] a)
    {
        try
        {
            RenderOptions.ProcessRenderMode = System.Windows.Interop.RenderMode.SoftwareOnly;
            var app = new Programa();
            var v = new Ventana();
            if (a.Length >= 2 && a[0] == "--foto") return v.Foto(a[1]); // para comprobarlo sin abrir la ventana
            if (a.Length >= 3 && a[0] == "--probar") return v.Prueba(a[1], a[2]); // instala sin ventana: ISO y carpeta
            return app.Run(v.W);
        }
        catch (Exception e) { MessageBox.Show(e.Message, "Rise to Honor PC"); return 1; }
    }
}

// Todo lo que se lance desde aqui se cierra con el instalador, tambien los compiladores que abre bash.
class Grupo
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr a, string n);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr j, int clase, IntPtr datos, int largo);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
    [DllImport("kernel32.dll")] static extern bool TerminateJobObject(IntPtr j, uint codigo);
    readonly IntPtr j = CreateJobObject(IntPtr.Zero, null);
    public Grupo()
    {
        const int Largo = 144; // JOBOBJECT_EXTENDED_LIMIT_INFORMATION en 64 bits; LimitFlags esta en el byte 16
        var m = Marshal.AllocHGlobal(Largo);
        for (int i = 0; i < Largo; i++) Marshal.WriteByte(m, i, 0);
        Marshal.WriteInt32(m, 16, 0x2000); // cerrar todo al cerrar el grupo
        SetInformationJobObject(j, 9, m, Largo);
        Marshal.FreeHGlobal(m);
    }
    public void Mete(Process p) { AssignProcessToJobObject(j, p.Handle); }
    public void Para() { TerminateJobObject(j, 1); }
}

class Ventana
{
    public Window W;
    static readonly bool Es = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "es";
    static string T(string es, string en) { return Es ? es : en; }
    TextBox iso, carpeta, registro;
    TextBlock paso, aviso;
    ProgressBar barra;
    Button instalar, elegirIso, elegirCarpeta;
    CheckBox accesos;
    Grupo grupo;
    volatile bool trabajando, parado;
    bool listo;
    string error;

    const string Xaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
  Title='Rise to Honor PC' Width='760' Height='600' MinWidth='640' MinHeight='540' WindowStartupLocation='CenterScreen'
  Background='#0B0C0F' FontFamily='Segoe UI' FontSize='14' Foreground='#F1EFEA' UseLayoutRounding='True'>
 <Window.Resources>
  <Style TargetType='TextBox'><Setter Property='Background' Value='#16181D'/><Setter Property='Foreground' Value='#F1EFEA'/><Setter Property='BorderBrush' Value='#2A2D35'/>
   <Setter Property='Padding' Value='8,7'/><Setter Property='CaretBrush' Value='#E0AE55'/><Setter Property='VerticalContentAlignment' Value='Center'/></Style>
  <Style TargetType='Button'><Setter Property='Foreground' Value='#F1EFEA'/><Setter Property='Background' Value='#22252D'/><Setter Property='Cursor' Value='Hand'/>
   <Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Button'>
    <Border x:Name='B' Background='{TemplateBinding Background}' CornerRadius='6' Padding='18,8'><ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/></Border>
    <ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter TargetName='B' Property='Opacity' Value='.85'/></Trigger>
     <Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='B' Property='BorderBrush' Value='#E0AE55'/><Setter TargetName='B' Property='BorderThickness' Value='1'/></Trigger>
     <Trigger Property='IsEnabled' Value='False'><Setter TargetName='B' Property='Opacity' Value='.4'/></Trigger></ControlTemplate.Triggers>
   </ControlTemplate></Setter.Value></Setter></Style>
 </Window.Resources>
 <Grid Margin='32,26'>
  <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition Height='Auto'/><RowDefinition Height='Auto'/><RowDefinition Height='Auto'/><RowDefinition Height='*'/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
  <StackPanel><TextBlock x:Name='Titulo' FontSize='28' FontWeight='SemiBold'/><TextBlock x:Name='Intro' Foreground='#9A9CA5' TextWrapping='Wrap' Margin='0,6,0,20'/></StackPanel>
  <Grid Grid.Row='1' Margin='0,0,0,14'><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width='Auto'/></Grid.ColumnDefinitions><Grid.RowDefinitions><RowDefinition/><RowDefinition/></Grid.RowDefinitions>
   <TextBlock x:Name='RotuloIso' Margin='0,0,0,5'/><TextBox x:Name='Iso' Grid.Row='1' IsReadOnly='True'/><Button x:Name='ElegirIso' Grid.Row='1' Grid.Column='1' Margin='8,0,0,0'/></Grid>
  <Grid Grid.Row='2' Margin='0,0,0,14'><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width='Auto'/></Grid.ColumnDefinitions><Grid.RowDefinitions><RowDefinition/><RowDefinition/></Grid.RowDefinitions>
   <TextBlock x:Name='RotuloCarpeta' Margin='0,0,0,5'/><TextBox x:Name='Carpeta' Grid.Row='1'/><Button x:Name='ElegirCarpeta' Grid.Row='1' Grid.Column='1' Margin='8,0,0,0'/></Grid>
  <CheckBox x:Name='Accesos' Grid.Row='3' IsChecked='True' Foreground='#F1EFEA' Margin='0,0,0,14'/>
  <TextBox x:Name='Registro' Grid.Row='4' IsReadOnly='True' FontFamily='Consolas' FontSize='12' Foreground='#9A9CA5' VerticalContentAlignment='Top' VerticalScrollBarVisibility='Auto' TextWrapping='Wrap'/>
  <Grid Grid.Row='5' Margin='0,16,0,0'><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width='Auto'/></Grid.ColumnDefinitions>
   <StackPanel VerticalAlignment='Center' Margin='0,0,20,0'><TextBlock x:Name='Paso' TextWrapping='Wrap'/><TextBlock x:Name='Aviso' Foreground='#FF8A73' TextWrapping='Wrap'/>
    <ProgressBar x:Name='Barra' Height='6' Margin='0,8,0,0' Background='#22252D' Foreground='#E0AE55' BorderThickness='0' Maximum='100'/></StackPanel>
   <Button x:Name='Instalar' Grid.Column='1' Background='#C2361F' MinWidth='130' FontWeight='SemiBold'/></Grid>
 </Grid>
</Window>";

    public Ventana()
    {
        W = (Window)XamlReader.Parse(Xaml);
        iso = Busca<TextBox>("Iso"); carpeta = Busca<TextBox>("Carpeta"); registro = Busca<TextBox>("Registro");
        paso = Busca<TextBlock>("Paso"); aviso = Busca<TextBlock>("Aviso"); barra = Busca<ProgressBar>("Barra");
        instalar = Busca<Button>("Instalar"); elegirIso = Busca<Button>("ElegirIso"); elegirCarpeta = Busca<Button>("ElegirCarpeta"); accesos = Busca<CheckBox>("Accesos");
        Busca<TextBlock>("Titulo").Text = T("Jet Li: Cuestión de Honor para PC", "Rise to Honor for PC");
        Busca<TextBlock>("Intro").Text = T(
            "Aquí no viene el juego: hace falta la ISO de tu disco PAL europeo (SCES-51971). Se traduce y se compila en tu PC, así que tarda un rato. Descarga unos 300 MB de herramientas y ocupa unos 2 GB, más la ISO si está en otra unidad.",
            "The game is not included: you need the ISO of your European PAL disc (SCES-51971). It is translated and compiled on your PC, so it takes a while. It downloads about 300 MB of tools and uses about 2 GB, plus the ISO if that is on another drive.");
        Busca<TextBlock>("RotuloIso").Text = T("ISO de tu disco", "ISO of your disc");
        Busca<TextBlock>("RotuloCarpeta").Text = T("Dónde instalarlo", "Install folder");
        elegirIso.Content = elegirCarpeta.Content = T("Elegir…", "Browse…");
        accesos.Content = T("Crear accesos directos en el escritorio", "Create desktop shortcuts");
        instalar.Content = T("Instalar", "Install");
        carpeta.Text = Path.Combine(Path.GetPathRoot(Environment.SystemDirectory), T("Juegos", "Games"), "Rise to Honor PC");
        paso.Text = T("Elige la ISO para empezar.", "Choose the ISO to start.");
        try
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("icono.ico"))
                W.Icon = BitmapFrame.Create(s, BitmapCreateOptions.None, BitmapCacheOption.OnLoad);
        }
        catch { }
        elegirIso.Click += (s, e) =>
        {
            var d = new Microsoft.Win32.OpenFileDialog { Filter = "ISO (*.iso)|*.iso", Title = T("Elige la ISO de tu disco PAL", "Choose the ISO of your PAL disc") };
            if (d.ShowDialog(W) == true) PonIso(d.FileName);
        };
        elegirCarpeta.Click += (s, e) =>
        {
            using (var d = new System.Windows.Forms.FolderBrowserDialog { Description = T("Se creará dentro la carpeta «Rise to Honor PC».", "A folder named \"Rise to Honor PC\" will be created inside.") })
                if (d.ShowDialog() == System.Windows.Forms.DialogResult.OK) carpeta.Text = Path.Combine(d.SelectedPath, "Rise to Honor PC");
        };
        W.AllowDrop = true;
        W.Drop += (s, e) => { var f = e.Data.GetData(DataFormats.FileDrop) as string[]; if (!trabajando && f != null && f.Length == 1) PonIso(f[0]); };
        instalar.IsEnabled = false;
        instalar.Click += (s, e) => { if (listo) Juega(); else if (trabajando) Cancela(); else Empieza(); };
        W.Closing += (s, e) => { if (trabajando) { if (Cancela()) W.Hide(); else e.Cancel = true; } };
    }

    T1 Busca<T1>(string n) where T1 : class { return (T1)W.FindName(n); }

    void PonIso(string f)
    {
        iso.Text = f;
        string c = null, mal = null;
        try { c = Disco.Codigo(f); } catch (Exception e) { mal = e.Message; }
        if (mal == null && c == null) mal = T("Ese archivo no es una ISO de PS2.", "That file is not a PS2 ISO.");
        else if (mal == null && c != Disco.Pal) mal = T("Ese disco es " + c + ". Solo funciona la versión PAL europea (SCES-51971).", "That disc is " + c + ". Only the European PAL version (SCES-51971) works.");
        aviso.Text = mal ?? "";
        instalar.IsEnabled = mal == null;
        paso.Text = mal == null ? T("Es el disco correcto. Todo listo para instalar.", "That is the right disc. Ready to install.") : "";
    }

    void Empieza()
    {
        // las mismas pegas que pone instalar.ps1, pero antes de copiar nada
        string donde = carpeta.Text.Trim().TrimEnd('\\'), mal = null;
        if (donde.Length < 4 || donde[1] != ':') mal = T("Elige una carpeta.", "Choose a folder.");
        else if (donde.Length > 60 || System.Text.RegularExpressions.Regex.IsMatch(donde, @"[^\x20-\x7E]|[;%\[\]!&^']")) mal = T("Elige una carpeta corta (60 letras) y sin tildes ni símbolos raros.", "Choose a short folder (60 characters) with plain letters only.");
        else if (Directory.Exists(donde) && Directory.GetFileSystemEntries(donde).Length > 0 && !File.Exists(Path.Combine(donde, @"analisis\instalador\instalar.ps1"))) mal = T("Esa carpeta ya tiene otras cosas. Elige una vacía o nueva.", "That folder already holds other things. Choose an empty or new one.");
        aviso.Text = mal ?? "";
        if (mal != null) return;
        trabajando = true; parado = false; error = null; barra.Value = 0; registro.Clear();
        iso.IsEnabled = carpeta.IsEnabled = elegirIso.IsEnabled = elegirCarpeta.IsEnabled = accesos.IsEnabled = false;
        instalar.Content = T("Cancelar", "Cancel");
        string laIso = iso.Text; bool sin = accesos.IsChecked != true;
        new Thread(() =>
        {
            bool bien = false;
            try { bien = Trabaja(laIso, donde, sin, Linea); }
            catch (Exception e) { error = e.Message; }
            W.Dispatcher.BeginInvoke(new Action(() => Acaba(bien)));
        }) { IsBackground = true }.Start();
    }

    // Saca los archivos y lanza instalar.ps1; cada linea que escribe va a "di".
    bool Trabaja(string laIso, string donde, bool sinAccesos, Action<string> di)
    {
        di("@paso " + T("Copiando los archivos del port", "Copying the files of the port"));
        Directory.CreateDirectory(donde);
        string fin = Path.GetFullPath(donde) + "\\";
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("paquete.zip"))
        using (var z = new ZipArchive(s))
            foreach (var x in z.Entries)
            {
                if (parado) return false;
                var f = Path.GetFullPath(Path.Combine(fin, x.FullName));
                if (!f.StartsWith(fin, StringComparison.OrdinalIgnoreCase)) continue;
                if (x.FullName.EndsWith("/")) { Directory.CreateDirectory(f); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(f));
                x.ExtractToFile(f, true); // ajustes y partidas no van en el paquete: al reinstalar se quedan
            }
        var i = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
            "-NoProfile -ExecutionPolicy Bypass -File \"" + Path.Combine(donde, @"analisis\instalador\instalar.ps1") + "\" -Exe -Iso \"" + laIso + "\"" + (sinAccesos ? " -SinAccesos" : ""))
        { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, StandardOutputEncoding = new UTF8Encoding(false), WorkingDirectory = donde };
        grupo = new Grupo();
        using (var p = Process.Start(i))
        {
            grupo.Mete(p);
            if (parado) grupo.Para();
            for (string l; (l = p.StandardOutput.ReadLine()) != null;) di(l);
            p.WaitForExit();
            return p.ExitCode == 0;
        }
    }

    void Linea(string l)
    {
        W.Dispatcher.BeginInvoke(new Action(() =>
        {
            double n;
            if (l.StartsWith("@paso ")) { paso.Text = l.Substring(6); registro.AppendText(DateTime.Now.ToString("HH:mm") + "  " + l.Substring(6) + "\r\n"); registro.ScrollToEnd(); }
            else if (l.StartsWith("@pct ")) { if (double.TryParse(l.Substring(5), NumberStyles.Any, CultureInfo.InvariantCulture, out n)) barra.Value = n; }
            else if (l.StartsWith("@error ")) error = l.Substring(7);
        }));
    }

    void Acaba(bool bien)
    {
        trabajando = false;
        if (bien) { listo = true; instalar.Content = T("Jugar", "Play"); barra.Value = 100; registro.AppendText(T(
            "\r\nAbre «Configurador» para la resolución, los efectos y los controles.\r\nTras jugar un rato, ejecuta Recompilar.cmd en la carpeta: el juego irá más rápido en las zonas por las que ya has pasado.\r\nPara desinstalarlo, borra la carpeta.",
            "\r\nOpen \"Settings\" for resolution, effects and controls.\r\nAfter playing for a while, run Recompilar.cmd in the folder: the game gets faster in the areas you have visited.\r\nTo uninstall, delete the folder.")); return; }
        iso.IsEnabled = carpeta.IsEnabled = elegirIso.IsEnabled = elegirCarpeta.IsEnabled = accesos.IsEnabled = true;
        instalar.Content = T("Reintentar", "Try again");
        paso.Text = parado ? T("Cancelado. Al reintentar sigue donde se quedó.", "Cancelled. Trying again continues where it stopped.") : "";
        aviso.Text = parado ? "" : (error ?? T("Ha fallado la instalación.", "The installation failed."));
        if (!parado) registro.AppendText("\r\n" + T("Detalles en ", "Details in ") + Path.Combine(carpeta.Text.Trim(), "instalacion.log"));
    }

    bool Cancela()
    {
        if (MessageBox.Show(W, T("¿Parar la instalación?", "Stop the installation?"), W.Title, MessageBoxButton.YesNo) != MessageBoxResult.Yes) return false;
        parado = true;
        if (grupo != null) grupo.Para();
        return true;
    }

    void Juega()
    {
        string donde = carpeta.Text.Trim();
        Process.Start(new ProcessStartInfo("cmd.exe", "/c \"\"" + Path.Combine(donde, "Jugar.bat") + "\"\"") { WorkingDirectory = donde, UseShellExecute = false });
        W.Close();
    }

    public int Prueba(string laIso, string donde)
    {
        using (var f = new StreamWriter(donde.TrimEnd('\\') + ".prueba.txt")) return Trabaja(laIso, donde, true, l => { f.WriteLine(l); f.Flush(); }) ? 0 : 1;
    }

    public int Foto(string png)
    {
        W.WindowStartupLocation = WindowStartupLocation.Manual; W.Left = -5000; W.ShowInTaskbar = false; W.ShowActivated = false; W.Show(); W.UpdateLayout();
        var c = (FrameworkElement)W.Content;
        var r = new RenderTargetBitmap((int)(c.ActualWidth + 64), (int)(c.ActualHeight + 52), 96, 96, PixelFormats.Pbgra32);
        var d = new DrawingVisual();
        using (var g = d.RenderOpen())
        {
            g.DrawRectangle(W.Background, null, new Rect(0, 0, r.Width, r.Height));
            g.DrawRectangle(new VisualBrush(c) { Stretch = Stretch.None }, null, new Rect(32, 26, c.ActualWidth, c.ActualHeight));
        }
        r.Render(d);
        var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(r));
        using (var f = File.Create(png)) e.Save(f);
        W.Close();
        return 0;
    }
}
