// Configurador de Jet Li: Cuestion de Honor. Un solo archivo, sin nada que instalar: lo compila compilar.ps1 con el C# que trae Windows.
// Guarda en ajustes.ini (lo leen Jugar.bat y el propio juego, que aplica al momento lo marcado como "al momento") y las teclas en keys.ini.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

[assembly: AssemblyTitle("Configurador - Jet Li: Cuestion de Honor")]
[assembly: AssemblyVersion("1.0.0.0")]

enum Tipo { Interruptor, Barra, Lista }

class Opcion
{
    public string Clave, Defecto, Titulo, Texto, Unidad = "%";
    public Tipo Tipo;
    public bool AlMomento;
    public double Min, Max = 100, Paso = 5;
    public string[] Valores, Nombres;
    public string Grupo;
    public Action Pinta; // pone en el control lo que hay guardado
}

class Pagina { public string Nombre, Icono, Texto; public List<Opcion> Opciones = new List<Opcion>(); }

static class Datos
{
    public static List<Pagina> Paginas = new List<Pagina>();
    static Pagina p;
    static string grupo;

    static void P(string nombre, string icono, string texto) { p = new Pagina { Nombre = nombre, Icono = icono, Texto = texto }; Paginas.Add(p); grupo = null; }
    static void G(string g) { grupo = g; }
    static Opcion Mete(Opcion o) { o.Grupo = grupo; grupo = null; p.Opciones.Add(o); return o; }
    static void I(string c, int d, bool momento, string t, string x) { Mete(new Opcion { Clave = c, Defecto = d.ToString(), Tipo = Tipo.Interruptor, AlMomento = momento, Titulo = t, Texto = x }); }
    static Opcion B(string c, int d, bool momento, string t, string x) { return Mete(new Opcion { Clave = c, Defecto = d.ToString(), Tipo = Tipo.Barra, AlMomento = momento, Titulo = t, Texto = x }); }
    static void L(string c, string d, bool momento, string t, string x, params string[] pares)
    {
        Mete(new Opcion { Clave = c, Defecto = d, Tipo = Tipo.Lista, AlMomento = momento, Titulo = t, Texto = x,
            Valores = pares.Where((s, i) => i % 2 == 0).ToArray(), Nombres = pares.Where((s, i) => i % 2 == 1).ToArray() });
    }

    static Datos()
    {
        P("Inicio", "\uE80F", "Elige un aspecto y a jugar. Todo se guarda solo.");

        P("Imagen", "\uE7F4", "Resolución, bordes y pantalla.");
        G("CALIDAD");
        L("CALIDAD", "auto", false, "Calidad general", "Automática mira tu tarjeta gráfica y elige. Manda en lo que esté puesto como «Según la calidad».", "auto", "Automática", "ultra", "Ultra (4K)", "alta", "Alta (1440p)", "media", "Media (1080p)", "baja", "Baja (PC flojo)");
        L("ESCALA", "auto", true, "Resolución interna", "A cuánto se dibuja el juego por dentro. Es lo que más nitidez da y lo que más gráfica gasta.", "auto", "Según la calidad", "1", "Original de PS2", "2", "720p", "3", "1080p", "4", "1440p", "5", "1800p", "6", "4K", "7", "4K y pico", "8", "5K");
        L("smooth", "2", true, "Suavizado de bordes", "Quita los dientes de sierra del escenario y los personajes sin tocar el marcador ni los textos.", "0", "Apagado", "1", "Normal", "2", "Fuerte");
        B("NITIDEZ", 50, true, "Nitidez", "Realza el detalle fino (AMD CAS). Con 0 se apaga.");
        G("TEXTURAS");
        L("ANISOTROPICO", "auto", true, "Filtro anisotrópico", "Suelos y paredes nítidos también de lejos y de lado.", "auto", "Según la calidad", "0", "Apagado", "2", "x2", "4", "x4", "8", "x8", "16", "x16");
        L("TRILINEAL", "auto", false, "Filtro trilineal", "Cambio suave entre texturas cercanas y lejanas.", "auto", "Según la calidad", "0", "Apagado", "1", "Como la PS2", "2", "Forzado");
        I("TEXTURAS", 1, false, "Texturas HD", "Usa tu pack de texturas HD si está hecho (RenderizarHD.bat). Si no, se ven las del disco.");
        G("PANTALLA");
        I("PANORAMICO", 1, true, "Panorámico 16:9", "Más campo a los lados, sin estirar la imagen. También se cambia con F1 dentro del juego.");
        I("PANTALLA_COMPLETA", 0, true, "Pantalla completa", "Al abrir el juego. F11 la cambia mientras juegas.");
        L("TELE", "0", true, "Efecto de televisor", "Imita la pantalla donde se jugaba esto en 2004.", "0", "Apagado", "1", "Líneas suaves", "2", "Líneas en diagonal", "3", "Tubo clásico", "4", "Ondas", "5", "Tele de tubo (Lottes)", "6", "Reducción suave", "7", "Rejilla de tubo");

        P("Iluminación", "\uE706", "Luz nueva calculada con la cámara y las distancias reales del juego.");
        G("GENERAL");
        I("effects", 1, true, "Efectos nuevos", "El interruptor general. F3 dentro del juego los quita y los pone para comparar.");
        L("quality", "1", true, "Calidad de los efectos", "Con cuánto detalle se calculan la oclusión, la luz rebotada y los reflejos.", "0", "Baja", "1", "Media", "2", "Alta", "3", "Máxima");
        G("OCLUSIÓN AMBIENTAL (HBAO)");
        L("ao", "2", true, "Oclusión ambiental", "Sombra suave donde se juntan las cosas: esquinas, pies, ropa. Da mucho volumen.", "0", "Apagada", "1", "Suave", "2", "Media", "3", "Fuerte");
        B("ao_radius", 50, true, "Alcance de la oclusión", "Lo ancha que es esa sombra.");
        B("ao_strength", 100, true, "Fuerza de la oclusión", "Lo oscura que es esa sombra.").Max = 200;
        G("LUZ");
        B("bounce", 50, true, "Luz rebotada", "La luz de una pared o un cartel tiñe lo que tiene al lado (iluminación global en pantalla).");
        B("bounce_radius", 50, true, "Alcance de la luz rebotada", "Hasta dónde llega ese rebote.");
        B("glow", 35, true, "Resplandor", "Halo en farolas, neones, ventanas y fuego (bloom).");
        B("glow_from", 65, true, "Desde qué brillo resplandece", "Más bajo: brillan más cosas.");
        B("glow_wide", 50, true, "Anchura del resplandor", "Lo que se abre el halo.");
        B("shafts", 20, true, "Rayos de luz", "Haces que salen del cielo y de las luces fuertes (god rays).");
        B("shaft_length", 60, true, "Largo de los rayos", "Lo que avanzan por la imagen.");
        B("rim", 30, true, "Luz de borde", "Un filo de luz recorta a los personajes contra el fondo (Fresnel).");
        G("SOMBRAS Y NIEBLA");
        B("shadows", 40, true, "Sombras suaves", "Personajes y objetos echan una sombra blanda sobre lo que tienen detrás. Quita algo de fps.");
        B("shadow_length", 40, true, "Largo de las sombras", "Hasta dónde llegan.");
        B("fog", 0, true, "Niebla con volumen", "Bruma que coge el color de las luces que tiene cerca.");
        B("fog_height", 40, true, "Altura de la niebla", "Baja: pegada al suelo. Alta: lo llena todo.");
        G("MATERIALES");
        B("relief", 40, true, "Relieve", "Saca bultos y grietas del dibujo de las texturas (mapa de normales).");
        B("gloss", 40, true, "Brillo de los materiales", "Lo liso brilla y lo rugoso no (mapa de rugosidad).");
        B("detail", 15, true, "Detalle fino", "Grano muy pequeño en paredes y suelos para que de cerca no se vean lisos (ruido procedural).");
        B("skin", 40, true, "Piel", "La luz entra un poco en la piel y las caras quedan más vivas (dispersión subsuperficial).");
        G("AGUA");
        B("mirror", 25, true, "Suelo mojado", "Los suelos reflejan lo que hay encima, como tras la lluvia.");
        B("caustics", 0, true, "Cáusticas del agua", "Dibujos de luz ondulante. El juego no dice qué es agua, así que salen en todos los suelos: mejor poco o nada.");

        P("Cine", "\uE714", "Cámara y película. Al gusto de cada uno.");
        G("ENFOQUE");
        B("focus", 0, true, "Desenfoque de fondo", "El fondo se desenfoca y el protagonista queda nítido. Se enfoca solo.");
        B("focus_range", 40, true, "Zona nítida", "Cuánto espacio se ve enfocado.");
        I("focus_near", 0, true, "Desenfocar también lo cercano", "Lo que está pegado a la cámara también se desenfoca.");
        G("MOVIMIENTO");
        B("motion", 0, true, "Desenfoque de movimiento", "Rastro suave cuando gira o avanza la cámara. Igual a cualquier velocidad de fps.");
        G("PELÍCULA");
        B("vignette", 15, true, "Viñeta", "Oscurece un poco las esquinas.");
        B("grain", 0, true, "Grano", "Grano de película.");
        B("fringe", 0, true, "Aberración cromática", "Los colores se separan un pelo en los bordes, como en una lente.");

        P("Color", "\uE790", "El tono de la imagen.");
        G("CONTRASTE DE CINE");
        B("aces", 40, true, "Tonos ACES", "Los blancos ya no se queman y las sombras ganan cuerpo, como en el cine.");
        G("ESTILO");
        L("style", "0", true, "Estilo de color", "Una gradación completa para todo el juego.", "0", "Original", "1", "Película", "2", "Vivo", "3", "Suave", "4", "Noche de Hong Kong", "5", "Acero frío", "6", "Tarde dorada", "7", "Blanco y negro");
        B("style_strength", 100, true, "Fuerza del estilo", "Mezcla entre el original y el estilo.");
        G("AJUSTE FINO DE LA ESCENA");
        B("colour", 105, true, "Saturación", "100 es el original.").Max = 200;
        var g = B("gamma", 105, true, "Claridad de las sombras", "100 es el original. Más alto: se ve mejor en lo oscuro."); g.Min = 60; g.Max = 160;
        G("BRILLO DE TODA LA PANTALLA");
        I("COLORES_VIVOS", 0, true, "Usar estos tres mandos", "Actúan sobre todo, también menús y vídeos.");
        B("BRILLO", 54, true, "Brillo", "50 es el original.").Paso = 1;
        B("CONTRASTE", 50, true, "Contraste", "50 es el original.").Paso = 1;
        B("SATURACION", 58, true, "Color", "50 es el original.").Paso = 1;
        G("CÓMIC");
        B("outline", 0, true, "Contorno de tinta", "Líneas negras alrededor de personajes y objetos.");
        L("steps", "0", true, "Sombreado de dibujo", "La luz se parte en escalones, como en un cómic (cel shading).", "0", "Apagado", "3", "3 tonos", "4", "4 tonos", "6", "6 tonos", "8", "8 tonos");

        P("Rendimiento", "\uE9D9", "Fps y gráfica.");
        G("VELOCIDAD");
        L("HZ", "240", false, "Fps máximos", "El juego baja solo si el PC no llega, sin ir nunca a cámara lenta. Por encima de los Hz de tu monitor no se nota.", "50", "50 (original)", "60", "60", "75", "75", "100", "100", "120", "120", "144", "144", "165", "165", "180", "180", "240", "240", "360", "360", "480", "480");
        I("PRIORIDAD", 1, false, "Prioridad alta", "El juego pasa por delante de los demás programas. En un PC cargado sube mucho los fps.");
        I("MOSTRAR_FPS", 0, true, "Ver los fps", "Un numerito arriba mientras juegas.");
        G("GRÁFICA");
        L("GRAFICOS", "auto", false, "DirectX", "Automático elige el que mejor va. Prueba el otro si ves algo raro.", "auto", "Automático", "dx12", "DirectX 12", "dx11", "DirectX 11");
        var t = new List<string> { "auto", "Automática" };
        foreach (string n in Tarjetas()) { t.Add(n); t.Add(n); }
        L("TARJETA", "auto", false, "Tarjeta gráfica", "Solo importa si tu PC tiene más de una, como muchos portátiles.", t.ToArray());
        L("MEZCLA", "auto", true, "Precisión de luces y humo", "Lo exactas que son las transparencias. Más alta gasta más gráfica.", "auto", "Según la calidad", "0", "Mínima", "1", "Básica", "2", "Media", "3", "Alta", "4", "Muy alta", "5", "Máxima");

        P("Sonido", "\uE767", "Volumen y retraso.");
        G("SONIDO");
        B("VOLUMEN", 100, true, "Volumen del juego", "Solo el del juego, no el de Windows.");
        var s = B("SONIDO", 60, false, "Retraso del sonido", "Menos: el golpe suena antes. Si el sonido se corta, súbelo a 90."); s.Min = 30; s.Max = 200; s.Unidad = " ms";
        G("IDIOMA");
        L("IDIOMA", "es", false, "Idioma de la consola", "El que el juego toma al arrancar.", "es", "Español", "en", "Inglés", "fr", "Francés", "de", "Alemán", "it", "Italiano");

        P("Controles", "\uE7FC", "Teclado y ratón. Los mandos de Xbox y PlayStation funcionan solos.");

        P("Avanzado", "\uE713", "Registros, vistas de prueba y archivos.");
        G("REGISTROS");
        I("REGISTRO", 0, false, "Registro completo", "Apunta todo para buscar fallos y tirones. Quita algo de velocidad.");
        I("EXTRAER", 0, false, "Guardar las texturas que salen", "Mientras juegas va guardando las texturas. Para el pack HD no hace falta.");
        G("PRUEBAS");
        L("view", "0", true, "Ver un efecto suelto", "Para afinar: enseña solo una parte del cálculo en vez del juego.", "0", "El juego normal", "1", "Oclusión ambiental", "2", "Luz rebotada", "3", "Relieve", "4", "Distancia", "5", "Reflejos");
        var r = B("reach", 100, true, "Distancia de los efectos", "Hasta dónde llegan la oclusión y la luz rebotada."); r.Min = 25; r.Max = 200;
    }

    static IEnumerable<string> Tarjetas()
    {
        var lista = new List<string>();
        try
        {
            using (var k = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"))
                foreach (string n in k.GetSubKeyNames().Where(x => x.Length == 4 && x.All(char.IsDigit)))
                    using (var s = k.OpenSubKey(n))
                    {
                        string d = s == null ? null : s.GetValue("DriverDesc") as string;
                        if (d != null && s.GetValue("HardwareInformation.qwMemorySize") != null && !lista.Contains(d)) lista.Add(d);
                    }
        }
        catch (Exception) { }
        return lista;
    }

    public static IEnumerable<Opcion> Todas { get { return Paginas.SelectMany(x => x.Opciones); } }

    // Los aspectos de la portada: cambian luz, cine y color; lo demás se queda como esté.
    public static readonly string[] Aspecto = { "effects", "ao", "ao_radius", "ao_strength", "bounce", "bounce_radius", "glow", "glow_from", "glow_wide", "shafts", "shaft_length", "mirror", "rim", "shadows", "shadow_length", "fog", "fog_height", "relief", "gloss", "detail", "skin", "caustics", "aces",
        "focus", "focus_range", "focus_near", "motion", "vignette", "grain", "fringe", "style", "style_strength", "colour", "gamma", "outline", "steps", "view", "COLORES_VIVOS" };
    const string Cero = "rim=0,shadows=0,fog=0,relief=0,gloss=0,detail=0,skin=0,aces=0,";
    public static readonly string[][] Aspectos = {
        new[] { "Original", "Como en la PS2, solo más nítido.", "#6B7280", Cero + "ao=0,bounce=0,glow=0,shafts=0,mirror=0,vignette=0,colour=100,gamma=100" },
        new[] { "Remaster", "La luz nueva, sin cambiar el ambiente.", "#D4A24C", "" },
        new[] { "Cine", "Fondo desenfocado, grano y color de película.", "#C2412D", "focus=45,motion=35,vignette=35,grain=20,fringe=15,shafts=30,style=1,style_strength=70,glow=45,aces=70,skin=60,shadows=50,fog=12" },
        new[] { "Noche de Hong Kong", "Neones, suelo mojado y tonos fríos.", "#2E9CB8", "style=4,style_strength=80,glow=60,glow_from=55,mirror=55,shafts=35,bounce=70,vignette=25,colour=115,gloss=70,rim=50,fog=20,aces=60" },
        new[] { "Puerto con niebla", "Bruma espesa y luces difusas.", "#7C94A6", "fog=65,fog_height=65,glow=50,glow_wide=75,shafts=45,style=5,style_strength=45,gloss=60,vignette=25" },
        new[] { "Cine negro", "Blanco y negro, sombras duras y grano.", "#B9BCC4", "style=7,shadows=80,shadow_length=60,rim=60,relief=60,aces=70,vignette=45,grain=20,fog=15" },
        new[] { "Cómic", "Tinta negra y luz por escalones.", "#8B5CF6", Cero + "outline=70,steps=4,ao=1,glow=25,mirror=0,style=2,style_strength=60,vignette=0,colour=115" },
        new[] { "A tope", "Todo encendido. Para gráficas potentes.", "#E05A2B", "ao=3,bounce=80,glow=50,shafts=45,mirror=50,focus=30,motion=30,vignette=25,grain=10,colour=110,relief=65,gloss=65,detail=30,skin=60,rim=50,shadows=60,fog=20,aces=60" } };

    // Las escenas de la vista previa: partidas guardadas del propio juego, en la carpeta pruebas. El número es su fotograma.
    public static readonly string[][] Escenas = { new[] { "Callejón", "callejon", "4500" }, new[] { "Neones", "neon", "56420" }, new[] { "Restaurante", "restaurante", "56620" }, new[] { "Primer plano", "cara", "56920" }, new[] { "Personajes", "personajes", "57480" } };
    public static readonly string[] ConVista = { "Iluminación", "Cine", "Color" };
}

class Ini // un archivo de lineas  nombre=valor  que conserva lo demás como esté
{
    readonly string ruta;
    readonly string separador;
    public Ini(string r, string s) { ruta = r; separador = s; }

    static string Nombre(string linea)
    {
        int i = linea.IndexOf('=');
        return i < 1 || linea.TrimStart().StartsWith("#") ? null : linea.Substring(0, i).Trim();
    }
    string[] Lineas() { try { return File.Exists(ruta) ? File.ReadAllLines(ruta, Encoding.UTF8) : new string[0]; } catch (IOException) { return new string[0]; } }

    public Dictionary<string, string> Lee()
    {
        var d = new Dictionary<string, string>();
        foreach (string l in Lineas()) { string n = Nombre(l); if (n != null) d[n] = l.Substring(l.IndexOf('=') + 1).Trim(); }
        return d;
    }
    public void Guarda(IEnumerable<KeyValuePair<string, string>> cambios, string cabecera)
    {
        var l = Lineas().ToList();
        if (l.Count == 0 && cabecera != null) l.Add(cabecera);
        foreach (var c in cambios)
        {
            int i = l.FindIndex(x => Nombre(x) == c.Key);
            string nueva = c.Key + separador + c.Value;
            if (i >= 0) { if (Nombre(l[i]) != null && l[i].Substring(l[i].IndexOf('=') + 1).Trim() != c.Value) l[i] = nueva; } else l.Add(nueva);
        }
        string tmp = ruta + ".nuevo"; // de una vez: el juego lo puede estar leyendo
        File.WriteAllText(tmp, string.Join("\r\n", l) + "\r\n", new UTF8Encoding(false));
        for (int intento = 0; ; intento++)
            try { if (File.Exists(ruta)) File.Replace(tmp, ruta, null); else File.Move(tmp, ruta); break; }
            catch (IOException) { if (intento > 20) throw; System.Threading.Thread.Sleep(20); }
    }
}

// Saca fotos del propio juego con unos ajustes puestos: lo abre sin ventana ni sonido en una partida guardada, unos segundos, y se
// queda con el último fotograma. De una en una, y nunca con el juego abierto. Las fotos se guardan (juego\vistas) para no repetirlas.
class Fotografo
{
    class Encargo { public int Escena; public string Post, Archivo; public bool Ancho, Prisa; public Action<BitmapSource> Listo; }
    readonly string carpeta, vistas, exe, tmp;
    readonly Dispatcher hilo;
    readonly List<Encargo> cola = new List<Encargo>();
    Process juego;
    public int Proceso = -1;
    public bool Parado; // el juego está abierto
    public string Tarjeta = "auto", Graficos = "auto";
    public bool Texturas = true;
    public bool Ocupado { get { return juego != null || cola.Count > 0; } }

    public Fotografo(string c, string raiz, Dispatcher d)
    {
        carpeta = c; hilo = d; vistas = Path.Combine(c, "vistas");
        exe = Path.Combine(raiz, @"ps2-native-recomp\build\native-rth_pal\ps2run.exe");
        tmp = Path.Combine(Path.GetTempPath(), "CuestionDeHonor_vista_" + Process.GetCurrentProcess().Id);
    }
    string Estado(int n) { return Path.Combine(carpeta, "pruebas", Datos.Escenas[n][1] + "_f" + Datos.Escenas[n][2] + ".state"); }
    public bool Hay(int n) { return File.Exists(exe) && File.Exists(Path.Combine(carpeta, "disc.iso")) && File.Exists(Estado(n)); }

    // prisa: la que está mirando; quita a la anterior que ya no hace falta
    public void Pide(int escena, string post, bool ancho, bool prisa, Action<BitmapSource> listo)
    {
        if (!Hay(escena)) return;
        string marca = escena + "|" + post + "|" + ancho + "|" + Texturas + "|" + File.GetLastWriteTimeUtc(exe).Ticks;
        using (var md5 = System.Security.Cryptography.MD5.Create()) marca = BitConverter.ToString(md5.ComputeHash(Encoding.UTF8.GetBytes(marca))).Replace("-", "").Substring(0, 16);
        string archivo = Path.Combine(vistas, marca + ".jpg");
        BitmapSource ya = Carga(archivo);
        if (ya != null) { listo(ya); return; }
        var e = new Encargo { Escena = escena, Post = post, Ancho = ancho, Prisa = prisa, Archivo = archivo, Listo = listo };
        if (prisa) cola.Insert(cola.TakeWhile(x => x.Prisa).Count(), e); else cola.Add(e);
        Sigue();
    }
    public void Olvida(bool prisa) { cola.RemoveAll(x => x.Prisa == prisa); }
    public void Para()
    {
        cola.Clear();
        try { if (juego != null) { juego.Kill(); juego.WaitForExit(3000); } } catch (Exception) { }
        for (int i = 0; i < 10 && Directory.Exists(tmp); i++) try { Directory.Delete(tmp, true); } catch (Exception) { System.Threading.Thread.Sleep(100); } // el juego tarda un momento en soltar los archivos
    }
    static BitmapSource Carga(string archivo)
    {
        try
        {
            if (!File.Exists(archivo)) return null;
            var b = new BitmapImage(); b.BeginInit(); b.CacheOption = BitmapCacheOption.OnLoad; b.UriSource = new Uri(archivo); b.EndInit(); b.Freeze();
            return b;
        }
        catch (Exception) { return null; }
    }

    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    struct Memoria { public uint Largo, Uso; public ulong Ram, RamLibre, Total, Libre, Virtual, VirtualLibre, Extra; }
    [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx(ref Memoria m);
    static bool HayMemoria() { var m = new Memoria { Largo = 64 }; return !GlobalMemoryStatusEx(ref m) || m.Libre > 6UL << 30; }

    void Sigue()
    {
        if (juego != null || cola.Count == 0) return;
        if (Parado || !HayMemoria()) { cola.Clear(); return; }
        Encargo e = cola[0]; cola.RemoveAt(0);
        try
        {
            Directory.CreateDirectory(tmp); Directory.CreateDirectory(vistas);
            foreach (string f in Directory.GetFiles(tmp, "*.ppm")) File.Delete(f);
            int fin = int.Parse(Datos.Escenas[e.Escena][2]) + 4;
            var i = new ProcessStartInfo(exe, "disc/SCES_519.71 --disc disc.iso --game-dir . --language es --memcard \"" + Path.Combine(tmp, "tarjeta.ps2") + "\" --load-state \"" + Estado(e.Escena) + "\" --frames " + fin + " --frame-every 4 --frames-dir \"" + tmp + "\" --widescreen-patches panoramico.txt" + (e.Ancho ? " --widescreen" : ""))
                { WorkingDirectory = carpeta, UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true, RedirectStandardOutput = true };
            var v = i.EnvironmentVariables;
            v["PS2_AUDIO_MUTE"] = "1"; v["PS2_PAD_NO_HARDWARE"] = "1"; v["PS2_GS"] = "pcsx2"; v["PS2_SCALE"] = "3"; v["PS2_POST_CAMERA"] = "2F1AD0"; v["PS2_POST_STEP"] = "0.0167"; v["PS2_POST"] = e.Post;
            if (Texturas) { v["PS2_TEXTURES"] = "texturas"; v["PS2_TEXTURES_LOAD"] = "2"; }
            if (Tarjeta != "auto") v["PS2_GS_ADAPTER"] = Tarjeta;
            if (Graficos != "auto") v["PS2_GS_API"] = Graficos == "dx12" ? "d3d12" : "d3d11";
            juego = new Process { StartInfo = i, EnableRaisingEvents = true };
            juego.OutputDataReceived += (s, x) => { }; juego.ErrorDataReceived += (s, x) => { };
            juego.Exited += (s, x) => { BitmapSource b = Revela(e); hilo.BeginInvoke(new Action(() => { juego = null; Proceso = -1; e.Listo(b); Sigue(); })); };
            juego.Start(); Proceso = juego.Id;
            juego.BeginOutputReadLine(); juego.BeginErrorReadLine();
            Process este = juego;
            var tope = new DispatcherTimer { Interval = TimeSpan.FromSeconds(45) };
            tope.Tick += (s, x) => { tope.Stop(); try { if (juego == este) este.Kill(); } catch (Exception) { } };
            tope.Start();
        }
        catch (Exception) { juego = null; Proceso = -1; e.Listo(null); }
    }
    BitmapSource Revela(Encargo e) // el .ppm del juego, a su forma en pantalla y a .jpg
    {
        try
        {
            byte[] d = File.ReadAllBytes(Directory.GetFiles(tmp, "*.ppm").OrderBy(x => x).Last());
            int p = 0; var n = new int[3];
            for (int k = -1; k < 3; k++) { int a = p; while (d[p] > 32) p++; if (k >= 0) n[k] = int.Parse(Encoding.ASCII.GetString(d, a, p - a)); p++; }
            var pix = new byte[n[0] * n[1] * 3]; Buffer.BlockCopy(d, p, pix, 0, pix.Length);
            double alto = 720, ancho = e.Ancho ? 1280 : 960;
            var b = new TransformedBitmap(BitmapSource.Create(n[0], n[1], 96, 96, PixelFormats.Rgb24, null, pix, n[0] * 3), new ScaleTransform(ancho / n[0], alto / n[1]));
            var j = new JpegBitmapEncoder { QualityLevel = 92 }; j.Frames.Add(BitmapFrame.Create(b));
            using (var f = File.Create(e.Archivo)) j.Save(f);
            foreach (var viejo in new DirectoryInfo(vistas).GetFiles("*.jpg").OrderByDescending(x => x.LastWriteTimeUtc).Skip(120)) viejo.Delete();
            return Carga(e.Archivo);
        }
        catch (Exception) { return null; }
    }
}

// Dos fotos una encima de otra con una raya que se arrastra: a la izquierda antes, a la derecha después.
class Comparador : Grid
{
    readonly Image antes = new Image { Stretch = Stretch.Fill }, despues = new Image { Stretch = Stretch.Fill };
    readonly Border raya = new Border { Width = 2, Background = Brushes.White, HorizontalAlignment = HorizontalAlignment.Left };
    readonly Border bola = new Border { Width = 34, Height = 34, CornerRadius = new CornerRadius(17), Background = Brushes.White, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Center };
    double parte = .5;
    public Comparador()
    {
        Background = new SolidColorBrush(Color.FromRgb(20, 22, 27)); Cursor = Cursors.SizeWE; Focusable = true; ClipToBounds = true;
        RenderOptions.SetBitmapScalingMode(antes, BitmapScalingMode.HighQuality); RenderOptions.SetBitmapScalingMode(despues, BitmapScalingMode.HighQuality);
        bola.Child = new TextBlock { Text = "\u25C0 \u25B6", FontSize = 9, Foreground = Brushes.Black, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
        Children.Add(despues); Children.Add(antes); Children.Add(raya); Children.Add(bola);
        Children.Add(Letrero("ANTES", HorizontalAlignment.Left)); Children.Add(Letrero("DESPUÉS", HorizontalAlignment.Right));
        SizeChanged += (s, e) => Parte();
        MouseLeftButtonDown += (s, e) => { Focus(); CaptureMouse(); Mueve(e.GetPosition(this).X); };
        MouseMove += (s, e) => { if (IsMouseCaptured) Mueve(e.GetPosition(this).X); };
        MouseLeftButtonUp += (s, e) => ReleaseMouseCapture();
        KeyDown += (s, e) => { if (e.Key == Key.Left || e.Key == Key.Right) { e.Handled = true; Mueve(ActualWidth * parte + (e.Key == Key.Left ? -20 : 20)); } };
        System.Windows.Automation.AutomationProperties.SetName(this, "Comparar antes y después");
    }
    static Border Letrero(string t, HorizontalAlignment l) { return new Border { Child = new TextBlock { Text = t, FontSize = 10.5, FontWeight = FontWeights.SemiBold, Foreground = Brushes.White }, Background = new SolidColorBrush(Color.FromArgb(170, 0, 0, 0)), CornerRadius = new CornerRadius(4), Padding = new Thickness(8, 4, 8, 4), Margin = new Thickness(10), HorizontalAlignment = l, VerticalAlignment = VerticalAlignment.Top, IsHitTestVisible = false }; }
    void Mueve(double x) { if (ActualWidth > 0) { parte = Math.Max(0, Math.Min(1, x / ActualWidth)); Parte(); } }
    void Parte()
    {
        double x = ActualWidth * parte;
        antes.Clip = new RectangleGeometry(new Rect(0, 0, x, ActualHeight));
        raya.Margin = new Thickness(x - 1, 0, 0, 0); bola.Margin = new Thickness(x - 17, 0, -40, 0);
    }
    public void Pon(BitmapSource a, BitmapSource d) { if (a != null) antes.Source = a; if (d != null) despues.Source = d; }
    public void Vacia() { antes.Source = despues.Source = null; }
}

class Programa : Application
{
    [STAThread]
    static int Main(string[] a)
    {
        try
        {
            var app = new Programa { ShutdownMode = ShutdownMode.OnMainWindowClose };
            var v = new Ventana();
            if (a.Length >= 3 && a[0] == "--foto") return v.Foto(a[1], int.Parse(a[2])); // para comprobarlo sin abrir la ventana
            if (a.Length >= 1 && a[0] == "--crear") { v.Crea(); return 0; } // Jugar.bat, la primera vez
            if (a.Length >= 1 && a[0] == "--defectos") { v.Restaura(); return 0; }
            if (a.Length >= 2 && a[0] == "--aspecto") { v.PonAspecto(int.Parse(a[1])); return 0; }
            bool nuevo;
            using (var uno = new System.Threading.Mutex(true, "Local\\ConfiguradorCuestionDeHonor", out nuevo))
            {
                if (!nuevo) { v.TraeLaOtra(); return 0; }
                System.Windows.Media.RenderOptions.ProcessRenderMode = System.Windows.Interop.RenderMode.SoftwareOnly; // con la grafica, en algunos PC la ventana sale en blanco
                return app.Run(v.W);
            }
        }
        catch (Exception e) { MessageBox.Show("No se ha podido abrir el configurador:\n\n" + e.Message, "Cuestión de Honor"); return 1; }
    }
}

class Ventana
{
    public Window W;
    readonly string raiz, carpeta;
    readonly Ini ini, teclas;
    readonly Dictionary<string, string> valores = new Dictionary<string, string>();
    readonly HashSet<string> cambiados = new HashSet<string>();
    readonly DispatcherTimer guardado = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(180) };
    readonly DispatcherTimer vigia = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1.5) };
    DateTime visto;
    StackPanel hoja, menu;
    ScrollViewer rollo;
    TextBlock titulo, subtitulo, estado;
    Button jugar;
    bool pintando;
    int pagina;
    readonly List<Border> tarjetas = new List<Border>();
    readonly List<Border> fotos = new List<Border>();
    readonly Fotografo fotografo;
    readonly Comparador comparador = new Comparador();
    readonly DispatcherTimer retraso = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(450) };
    readonly List<RadioButton> escenas = new List<RadioButton>();
    Border cabecera, marcoVista, grande, panel;
    TextBlock cabTitulo, cabTexto, textoVista;
    Dictionary<string, string> mio; // "Mi aspecto"
    int escena;
    DateTime arranque;
    Button esperando;
    string esperandoClave;

    static readonly string[][] Teclas = {
        new[] { "MOVERSE", "" }, new[] { "left_up", "Adelante" }, new[] { "left_down", "Atrás" }, new[] { "left_left", "Izquierda" }, new[] { "left_right", "Derecha" },
        new[] { "GOLPEAR (STICK DERECHO)", "" }, new[] { "right_up", "Hacia arriba" }, new[] { "right_down", "Hacia abajo" }, new[] { "right_left", "Hacia la izquierda" }, new[] { "right_right", "Hacia la derecha" },
        new[] { "BOTONES", "" }, new[] { "cross", "Cruz" }, new[] { "circle", "Círculo" }, new[] { "square", "Cuadrado" }, new[] { "triangle", "Triángulo" },
        new[] { "l1", "L1" }, new[] { "r1", "R1" }, new[] { "l2", "L2" }, new[] { "r2", "R2" }, new[] { "l3", "L3" }, new[] { "r3", "R3" }, new[] { "start", "Start" }, new[] { "select", "Select" },
        new[] { "CRUCETA", "" }, new[] { "dpad_up", "Arriba" }, new[] { "dpad_down", "Abajo" }, new[] { "dpad_left", "Izquierda" }, new[] { "dpad_right", "Derecha" } };

    public Ventana()
    {
        raiz = AppDomain.CurrentDomain.BaseDirectory;
        carpeta = Path.Combine(raiz, @"ps2-native-recomp\games\rth_pal");
        ini = new Ini(Path.Combine(raiz, "ajustes.ini"), "=");
        teclas = new Ini(Path.Combine(carpeta, "keys.ini"), " = ");
        W = (Window)XamlReader.Parse(Xaml.Texto);
        fotografo = new Fotografo(carpeta, raiz, W.Dispatcher);
        hoja = (StackPanel)W.FindName("Hoja"); menu = (StackPanel)W.FindName("Menu"); rollo = (ScrollViewer)W.FindName("Rollo");
        titulo = (TextBlock)W.FindName("Titulo"); subtitulo = (TextBlock)W.FindName("Subtitulo"); estado = (TextBlock)W.FindName("Estado");
        jugar = (Button)W.FindName("Jugar");
        jugar.Click += (s, e) => Juega();
        ((Button)W.FindName("Restaurar")).Click += (s, e) => PideRestaurar();
        Lee();
        LeeMio();
        MontaVista();
        for (int i = 0; i < Datos.Paginas.Count; i++)
        {
            int n = i;
            var b = new RadioButton { GroupName = "menu", Style = (Style)W.FindResource("Menu"), Content = Datos.Paginas[i].Nombre, Tag = Datos.Paginas[i].Icono };
            b.Checked += (s, e) => Abre(n);
            menu.Children.Add(b);
        }
        ((RadioButton)menu.Children[0]).IsChecked = true;
        guardado.Tick += (s, e) => Guarda();
        vigia.Tick += (s, e) => Vigila();
        vigia.Start();
        W.Closing += (s, e) => { if (cambiados.Count > 0) Guarda(); fotografo.Para(); };
        W.PreviewKeyDown += TeclaPulsada;
        W.PreviewMouseDown += RatonPulsado;
        W.PreviewMouseWheel += RuedaMovida;
        Vigila();
    }

    // --- lo guardado ---
    static bool DeTeclas(string clave) { return clave.StartsWith("keys:"); }
    DateTime Fecha() { return new DateTime(Math.Max(File.GetLastWriteTimeUtc(Path.Combine(raiz, "ajustes.ini")).Ticks, File.GetLastWriteTimeUtc(Path.Combine(carpeta, "keys.ini")).Ticks)); }

    void Lee()
    {
        visto = Fecha();
        var a = ini.Lee();
        var k = teclas.Lee();
        foreach (Opcion o in Datos.Todas)
        {
            string v;
            if (a.Count > 0 && !a.ContainsKey(o.Clave) && Datos.Aspecto.Contains(o.Clave)) { cambiados.Add(o.Clave); guardado.Start(); } // una opción nueva: que el juego la tenga también
            if (!(DeTeclas(o.Clave) ? k.TryGetValue(o.Clave.Substring(5), out v) : a.TryGetValue(o.Clave, out v)) || !Vale(o, v)) v = o.Defecto;
            valores[o.Clave] = v;
        }
        foreach (string[] t in Teclas) if (t[1] != "") { string v; valores["keys:" + t[0]] = k.TryGetValue(t[0], out v) ? v : "none"; }
    }
    static bool Vale(Opcion o, string v)
    {
        double n;
        if (o.Tipo == Tipo.Lista) return o.Valores.Contains(v);
        return double.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out n) && n >= o.Min && n <= o.Max;
    }
    void Pon(string clave, string v)
    {
        if (pintando || valores[clave] == v) return;
        valores[clave] = v;
        cambiados.Add(clave);
        guardado.Stop(); guardado.Start();
        PideVista();
    }
    void Guarda()
    {
        guardado.Stop();
        try
        {
            var todo = !File.Exists(Path.Combine(raiz, "ajustes.ini"));
            var a = Datos.Todas.Where(o => !DeTeclas(o.Clave) && (todo || cambiados.Contains(o.Clave))).Select(o => new KeyValuePair<string, string>(o.Clave, valores[o.Clave])).ToList();
            if (a.Count > 0) ini.Guarda(a, "# Ajustes de Cuestion de Honor. Los escribe Configurador.exe; tambien se pueden cambiar a mano.");
            var k = cambiados.Where(DeTeclas).Select(c => new KeyValuePair<string, string>(c.Substring(5), valores[c])).ToList();
            if (k.Count > 0) teclas.Guarda(k, null);
            bool reinicio = Jugando() && Datos.Todas.Any(o => !o.AlMomento && cambiados.Contains(o.Clave));
            cambiados.Clear();
            visto = Fecha();
            Dice(reinicio ? "Guardado. Este cambio se verá al volver a abrir el juego." : "Guardado");
        }
        catch (Exception e) { Dice("No se ha podido guardar: " + e.Message); }
    }
    void Dice(string t) { estado.Text = t; hasta = DateTime.Now.AddSeconds(4); }
    DateTime hasta;

    bool Jugando() { var p = Process.GetProcessesByName("ps2run"); int n = p.Count(x => x.Id != fotografo.Proceso); foreach (var x in p) x.Dispose(); return n > 0; }
    void Vigila()
    {
        bool j = Jugando();
        jugar.Content = j ? "JUGANDO" : "JUGAR";
        jugar.IsEnabled = !j;
        if (fotografo.Parado != j && (j || (DateTime.Now - arranque).TotalSeconds > 20)) { fotografo.Parado = j; if (!j) { PideVista(); PideTarjetas(); } else Vista(null); }
        if (DateTime.Now > hasta) estado.Text = j ? "El juego está abierto: lo marcado con un rayo cambia al momento." : "Todo se guarda solo.";
        if (cambiados.Count == 0 && Fecha() != visto) { Lee(); Pinta(); } // F1 dentro del juego, o a mano
    }

    public void Crea() { if (!File.Exists(Path.Combine(raiz, "ajustes.ini"))) Guarda(); }
    public void Restaura()
    {
        foreach (Opcion o in Datos.Todas) if (valores[o.Clave] != o.Defecto) { valores[o.Clave] = o.Defecto; cambiados.Add(o.Clave); }
        Guarda(); Pinta();
    }
    void PideRestaurar()
    {
        if (MessageBox.Show(W, "¿Dejar todos los ajustes como venían? Las teclas no se tocan.", "Restaurar", MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes) Restaura();
    }
    Dictionary<string, string> DelAspecto(int n)
    {
        if (n == Datos.Aspectos.Length) return mio;
        var d = Datos.Aspecto.ToDictionary(c => c, c => Datos.Todas.First(o => o.Clave == c).Defecto);
        foreach (string x in Datos.Aspectos[n][3].Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)) d[x.Split('=')[0]] = x.Split('=')[1];
        return d;
    }
    Dictionary<string, string> Actual() { return Datos.Aspecto.ToDictionary(c => c, c => valores[c]); }
    int Puesto() { for (int i = 0; i <= Datos.Aspectos.Length; i++) { var d = DelAspecto(i); if (d != null && d.All(x => valores[x.Key] == x.Value)) return i; } return -1; }
    string ArchivoMio { get { return Path.Combine(raiz, "mi_aspecto.ini"); } }
    void LeeMio()
    {
        var a = new Ini(ArchivoMio, "=").Lee();
        if (a.Count == 0) return;
        mio = DelAspecto(1);
        foreach (string c in Datos.Aspecto) { string v; if (a.TryGetValue(c, out v) && Vale(Datos.Todas.First(o => o.Clave == c), v)) mio[c] = v; }
    }
    void GuardaMio()
    {
        try { new Ini(ArchivoMio, "=").Guarda(Actual(), "# Tu propio aspecto. Lo escribe Configurador.exe."); mio = Actual(); Dice("Guardado como «Mi aspecto»."); }
        catch (Exception e) { Dice("No se ha podido guardar: " + e.Message); }
    }
    public void PonAspecto(int n)
    {
        if (n == Datos.Aspectos.Length && mio == null) { GuardaMio(); Abre(pagina); return; }
        if (mio == null && Puesto() < 0) { GuardaMio(); if (mio == null) return; Abre(pagina); } // lo que tenía a su gusto no se pierde al probar otro
        foreach (var x in DelAspecto(n)) if (valores[x.Key] != x.Value) { valores[x.Key] = x.Value; cambiados.Add(x.Key); }
        Guarda(); Pinta();
    }

    void Juega()
    {
        if (cambiados.Count > 0) Guarda();
        fotografo.Para(); fotografo.Parado = true; arranque = DateTime.Now; // que las fotos no se crucen con el juego mientras se abre
        try
        {
            Process.Start(new ProcessStartInfo("cmd.exe", "/c \"\"" + Path.Combine(raiz, "Jugar.bat") + "\"\"") { WorkingDirectory = raiz, UseShellExecute = false, CreateNoWindow = false });
            jugar.Content = "ABRIENDO…"; jugar.IsEnabled = false;
            Dice("Abriendo el juego…");
        }
        catch (Exception e) { fotografo.Parado = false; Dice("No se ha podido abrir el juego: " + e.Message); }
    }

    // --- la ventana ---
    Brush C(string n) { return (Brush)W.FindResource(n); }
    void Pinta()
    {
        pintando = true;
        foreach (Opcion o in Datos.Todas) if (o.Pinta != null) o.Pinta();
        pintando = false;
        if (Datos.Paginas[pagina].Nombre == "Controles") Abre(pagina);
        MarcaAspecto();
        PideVista();
    }
    void MarcaAspecto()
    {
        if (tarjetas.Count > 0) PintaCabecera();
        for (int i = 0; i < tarjetas.Count; i++)
        {
            var d = DelAspecto(i);
            bool este = d != null && d.All(x => valores[x.Key] == x.Value);
            tarjetas[i].BorderBrush = este ? C("Oro") : C("Linea");
            ((TextBlock)tarjetas[i].Tag).Visibility = este ? Visibility.Visible : Visibility.Hidden;
        }
    }

    void Abre(int n)
    {
        pagina = n;
        Pagina p = Datos.Paginas[n];
        esperando = null;
        foreach (Opcion o in Datos.Todas) o.Pinta = null;
        tarjetas.Clear(); fotos.Clear(); cabecera = null;
        hoja.Children.Clear();
        titulo.Text = p.Nombre; subtitulo.Text = p.Texto;
        rollo.ScrollToTop();
        pintando = true;
        if (p.Nombre == "Inicio") Portada();
        StackPanel bloque = null;
        foreach (Opcion o in p.Opciones)
        {
            if (o.Grupo != null || bloque == null) bloque = Bloque(o.Grupo);
            bloque.Children.Add(Fila(o.Titulo, o.Texto, o.AlMomento, Control(o), bloque.Children.Count > 0));
            o.Pinta();
        }
        if (p.Nombre == "Controles") PaginaTeclas();
        if (p.Nombre == "Avanzado") Archivos();
        pintando = false;
        MarcaAspecto();
        Coloca();
        if (p.Nombre == "Inicio") PideTarjetas();
        PideVista();
    }

    StackPanel Bloque(string nombre)
    {
        if (nombre != null) hoja.Children.Add(new TextBlock { Text = nombre, Style = (Style)W.FindResource("Grupo") });
        var s = new StackPanel();
        hoja.Children.Add(new Border { Style = (Style)W.FindResource("Caja"), Child = s });
        return s;
    }

    FrameworkElement Fila(string t, string x, bool momento, FrameworkElement control, bool raya)
    {
        var g = new Grid { Margin = new Thickness(20, 13, 20, 13) };
        g.ColumnDefinitions.Add(new ColumnDefinition());
        g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(240) });
        var s = new StackPanel { Margin = new Thickness(0, 0, 20, 0), VerticalAlignment = VerticalAlignment.Center };
        var cab = new TextBlock { FontSize = 14.5, Foreground = C("Texto"), TextWrapping = TextWrapping.Wrap };
        cab.Inlines.Add(t);
        if (momento) cab.Inlines.Add(new System.Windows.Documents.Run("  \uE945") { FontFamily = new FontFamily("Segoe MDL2 Assets"), FontSize = 11, Foreground = C("Oro") });
        if (momento) cab.ToolTip = "Cambia al momento, también con el juego abierto";
        s.Children.Add(cab);
        if (x != null) s.Children.Add(new TextBlock { Text = x, FontSize = 12.5, Foreground = C("Gris"), TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 3, 0, 0), LineHeight = 17 });
        g.Children.Add(s);
        control.HorizontalAlignment = HorizontalAlignment.Right; control.VerticalAlignment = VerticalAlignment.Center;
        System.Windows.Automation.AutomationProperties.SetName(control is DockPanel ? (FrameworkElement)((DockPanel)control).Children[1] : control, t);
        Grid.SetColumn(control, 1);
        g.Children.Add(control);
        return new Border { Child = g, BorderBrush = C("Linea"), BorderThickness = new Thickness(0, raya ? 1 : 0, 0, 0) };
    }

    FrameworkElement Control(Opcion o)
    {
        if (o.Tipo == Tipo.Interruptor)
        {
            var c = new CheckBox { Style = (Style)W.FindResource("Interruptor") };
            c.Checked += (s, e) => Pon(o.Clave, "1"); c.Unchecked += (s, e) => Pon(o.Clave, "0");
            o.Pinta = () => c.IsChecked = valores[o.Clave] != "0";
            return c;
        }
        if (o.Tipo == Tipo.Lista)
        {
            var c = new ComboBox { Width = 230, Style = (Style)W.FindResource("Lista") };
            foreach (string n in o.Nombres) c.Items.Add(n);
            c.SelectionChanged += (s, e) => { if (c.SelectedIndex >= 0) Pon(o.Clave, o.Valores[c.SelectedIndex]); };
            c.PreviewMouseWheel += (s, e) => { if (!c.IsDropDownOpen) { e.Handled = true; rollo.ScrollToVerticalOffset(rollo.VerticalOffset - e.Delta / 2.0); } };
            o.Pinta = () => c.SelectedIndex = Array.IndexOf(o.Valores, valores[o.Clave]);
            return c;
        }
        var d = new DockPanel { Width = 240 };
        var numero = new TextBlock { Width = 58, TextAlignment = TextAlignment.Right, Foreground = C("Texto"), FontSize = 13.5, VerticalAlignment = VerticalAlignment.Center };
        DockPanel.SetDock(numero, Dock.Right);
        var b = new Slider { Style = (Style)W.FindResource("Barra"), Minimum = o.Min, Maximum = o.Max, TickFrequency = o.Paso, SmallChange = o.Paso, LargeChange = o.Paso * 2, IsSnapToTickEnabled = true, ToolTip = "Doble clic: como venía (" + o.Defecto + ")" };
        b.ValueChanged += (s, e) => { string v = Math.Round(b.Value).ToString(CultureInfo.InvariantCulture); numero.Text = v + o.Unidad; Pon(o.Clave, v); };
        b.MouseDoubleClick += (s, e) => b.Value = double.Parse(o.Defecto, CultureInfo.InvariantCulture);
        o.Pinta = () => { b.Value = double.Parse(valores[o.Clave], CultureInfo.InvariantCulture); numero.Text = Math.Round(b.Value) + o.Unidad; };
        d.Children.Add(numero); d.Children.Add(b);
        return d;
    }

    // --- las fotos del juego ---
    static string Post(Dictionary<string, string> d) { return string.Join(",", d.Where(x => char.IsLower(x.Key[0])).Select(x => x.Key + "=" + x.Value)); }
    string PostDe(Dictionary<string, string> aspecto) // un aspecto, con la calidad y el suavizado de ahora
    {
        var d = new Dictionary<string, string>(aspecto);
        foreach (string c in new[] { "smooth", "quality", "reach" }) d[c] = valores[c];
        return Post(d);
    }
    void AjustaFotografo() { fotografo.Tarjeta = valores["TARJETA"]; fotografo.Graficos = valores["GRAFICOS"]; fotografo.Texturas = valores["TEXTURAS"] != "0"; }
    static ImageBrush Lienzo(BitmapSource b) { var i = new ImageBrush(b) { Stretch = Stretch.UniformToFill, AlignmentY = AlignmentY.Center }; RenderOptions.SetBitmapScalingMode(i, BitmapScalingMode.HighQuality); return i; }

    void MontaVista()
    {
        panel = (Border)W.FindName("Panel"); grande = (Border)W.FindName("Grande");
        marcoVista = new Border { CornerRadius = new CornerRadius(8), BorderBrush = C("Linea"), BorderThickness = new Thickness(1), Child = comparador };
        var s = new StackPanel();
        s.Children.Add(marcoVista);
        textoVista = new TextBlock { Foreground = C("Gris"), FontSize = 12.5, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 10, 0, 12), LineHeight = 17 };
        s.Children.Add(textoVista);
        var w = new WrapPanel();
        for (int i = 0; i < Datos.Escenas.Length; i++)
        {
            int n = i;
            if (!fotografo.Hay(i)) continue;
            var b = new RadioButton { GroupName = "escena", Style = (Style)W.FindResource("Ficha"), Content = Datos.Escenas[i][0], IsChecked = escenas.Count == 0 };
            if (escenas.Count == 0) escena = i;
            b.Checked += (x, e) => { escena = n; comparador.Vacia(); PideVista(); };
            escenas.Add(b); w.Children.Add(b);
        }
        s.Children.Add(w);
        var a = new Button { Content = "Ver en grande", Style = (Style)W.FindResource("Boton"), HorizontalAlignment = HorizontalAlignment.Left, Margin = new Thickness(0, 6, 0, 0) };
        a.Click += (x, e) => Amplia(true);
        s.Children.Add(a);
        panel.Child = s;
        retraso.Tick += (x, e) => { retraso.Stop(); HazVista(); };
        W.SizeChanged += (x, e) => Coloca();
    }
    void Coloca() { Coloca(W.ActualWidth > 0 ? W.ActualWidth : W.Width); }
    void Coloca(double ancho) // el panel de la vista, si cabe y si la página lo usa
    {
        bool si = escenas.Count > 0 && ancho >= 1200 && Datos.ConVista.Contains(Datos.Paginas[pagina].Nombre);
        panel.Visibility = si ? Visibility.Visible : Visibility.Collapsed;
        panel.Width = Math.Max(440, Math.Min(760, (ancho - 232) * .43));
        double forma = valores["PANORAMICO"] != "0" ? 16 / 9.0 : 4 / 3.0;
        if (grande.Visibility == Visibility.Visible)
        {
            double alto = (W.ActualHeight > 0 ? W.ActualHeight : W.Height) - 190, an = Math.Min(ancho - 100, alto * forma);
            comparador.Width = an; comparador.Height = an / forma;
        }
        else { comparador.Width = double.NaN; comparador.Height = (panel.Width - 2) / forma; }
    }
    void Amplia(bool si)
    {
        if (si == (grande.Visibility == Visibility.Visible)) return;
        if (si)
        {
            marcoVista.Child = null;
            var s = new StackPanel { VerticalAlignment = VerticalAlignment.Center, HorizontalAlignment = HorizontalAlignment.Center };
            s.Children.Add(comparador);
            var b = new Button { Content = "Volver", Style = (Style)W.FindResource("Boton"), HorizontalAlignment = HorizontalAlignment.Center, Margin = new Thickness(0, 18, 0, 0) };
            b.Click += (x, e) => Amplia(false);
            s.Children.Add(b);
            grande.Child = s; grande.Visibility = Visibility.Visible; b.Focus();
        }
        else { ((StackPanel)grande.Child).Children.Clear(); grande.Child = null; grande.Visibility = Visibility.Collapsed; marcoVista.Child = comparador; }
        Coloca();
    }
    void Vista(string t) { textoVista.Text = t ?? "Con el juego abierto no hay vista previa: los cambios se ven en el propio juego."; }
    void PideVista()
    {
        if (panel == null || escenas.Count == 0 || !Datos.ConVista.Contains(Datos.Paginas[pagina].Nombre)) return;
        retraso.Stop(); retraso.Start();
    }
    void HazVista()
    {
        if (Jugando()) { fotografo.Parado = true; Vista(null); return; }
        AjustaFotografo(); Coloca();
        fotografo.Olvida(true);
        int n = escena; bool ancho = valores["PANORAMICO"] != "0";
        string post = PostDe(Actual());
        bool hecho = false;
        Vista("Sacando la foto con tus ajustes…");
        fotografo.Pide(n, "effects=0", ancho, true, b => { if (n == escena) comparador.Pon(b, null); });
        fotografo.Pide(n, post, ancho, true, b =>
        {
            if (n != escena || post != PostDe(Actual())) return;
            hecho = true; comparador.Pon(null, b);
            Vista(b == null ? "No se ha podido sacar la foto del juego." : "El juego de verdad con lo que tienes puesto. Arrastra la raya. Se actualiza sola al cambiar algo. El brillo de toda la pantalla, la nitidez y el efecto de televisor no salen aquí.");
        });
        if (!hecho && !fotografo.Ocupado) Vista("Ahora no hay memoria libre para la vista previa.");
    }
    void PideTarjetas()
    {
        if (fotos.Count == 0 || escenas.Count == 0 || Jugando()) return;
        AjustaFotografo();
        fotografo.Olvida(false);
        var destino = fotos.ToList();
        for (int i = 0; i < destino.Count; i++)
        {
            Border f = destino[i]; int n = i; var d = DelAspecto(i);
            if (d == null) continue;
            int e = fotografo.Hay(4) ? 4 : escena;
            fotografo.Pide(e, PostDe(d), true, false, b => { if (b == null) return; f.Background = Lienzo(b); if (cabecera != null && Puesto() == n) PintaCabecera(); });
        }
        if (Puesto() < 0) fotografo.Pide(fotografo.Hay(4) ? 4 : escena, PostDe(Actual()), true, false, b => { if (b != null && cabecera != null) cabecera.Background = Lienzo(b); });
    }
    void PintaCabecera()
    {
        if (cabecera == null) return;
        int n = Puesto();
        cabTitulo.Text = n < 0 ? "A tu gusto" : n == Datos.Aspectos.Length ? "Mi aspecto" : Datos.Aspectos[n][0];
        Func<string, string> nombre = c => { Opcion o = Datos.Todas.First(x => x.Clave == c); int k = Array.IndexOf(o.Valores, valores[c]); return k < 0 ? valores[c] : o.Nombres[k]; };
        cabTexto.Text = "Calidad " + nombre("CALIDAD") + "   ·   hasta " + valores["HZ"] + " fps   ·   " + (valores["TEXTURAS"] != "0" ? "texturas HD" : "texturas del disco");
        if (n >= 0 && fotos[n].Background is ImageBrush) cabecera.Background = fotos[n].Background;
    }

    void Portada()
    {
        // lo que hay puesto, en grande
        cabTitulo = new TextBlock { FontSize = 30, FontWeight = FontWeights.Bold, Foreground = Brushes.White };
        cabTexto = new TextBlock { FontSize = 13.5, Foreground = new SolidColorBrush(Color.FromRgb(214, 212, 206)), Margin = new Thickness(0, 6, 0, 0) };
        var c0 = new StackPanel { VerticalAlignment = VerticalAlignment.Bottom, Margin = new Thickness(26, 0, 26, 22) };
        c0.Children.Add(new TextBlock { Text = "ASPECTO PUESTO", FontSize = 11.5, FontWeight = FontWeights.SemiBold, Foreground = C("Oro"), Margin = new Thickness(0, 0, 0, 4) });
        c0.Children.Add(cabTitulo); c0.Children.Add(cabTexto);
        var velo = new Border { CornerRadius = new CornerRadius(11), Child = c0, Background = new LinearGradientBrush(Color.FromArgb(235, 11, 12, 15), Color.FromArgb(20, 11, 12, 15), new Point(0, .6), new Point(.85, .2)) };
        cabecera = new Border { Height = 250, CornerRadius = new CornerRadius(11), Margin = new Thickness(0, 18, 0, 0), Child = velo, Background = new LinearGradientBrush(Color.FromRgb(74, 24, 17), Color.FromRgb(20, 22, 27), 0) };
        hoja.Children.Add(cabecera);

        hoja.Children.Add(new TextBlock { Text = "ELIGE UN ASPECTO", Style = (Style)W.FindResource("Grupo") });
        var u = new UniformGrid { Columns = 3, Margin = new Thickness(-6, 0, -6, 0) };
        for (int i = 0; i <= Datos.Aspectos.Length; i++)
        {
            int n = i;
            bool propio = i == Datos.Aspectos.Length;
            string[] a = propio ? new[] { "Mi aspecto", mio == null ? "Clic para guardar aquí lo que tienes puesto ahora." : "Lo que guardaste tú.", "#C2361F" } : Datos.Aspectos[i];
            var color = (Color)ColorConverter.ConvertFromString(a[2]);
            var s = new StackPanel { Margin = new Thickness(15, 11, 15, 14) };
            var marca = new TextBlock { Text = "\uE73E", FontFamily = new FontFamily("Segoe MDL2 Assets"), Foreground = C("Oro"), FontSize = 14, HorizontalAlignment = HorizontalAlignment.Right, VerticalAlignment = VerticalAlignment.Center };
            var cab = new Grid();
            cab.Children.Add(new TextBlock { Text = a[0], FontSize = 15.5, FontWeight = FontWeights.SemiBold, Foreground = C("Texto") });
            cab.Children.Add(marca);
            s.Children.Add(cab);
            s.Children.Add(new TextBlock { Text = a[1], FontSize = 12.5, Foreground = C("Gris"), TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 3, 0, 0), LineHeight = 17 });
            var g = new Grid();
            g.RowDefinitions.Add(new RowDefinition { Height = new GridLength(150) });
            g.RowDefinitions.Add(new RowDefinition());
            var foto = new Border { CornerRadius = new CornerRadius(8.5, 8.5, 0, 0), Background = new LinearGradientBrush(color, Color.FromRgb((byte)(color.R / 5), (byte)(color.G / 5), (byte)(color.B / 5)), 25) };
            fotos.Add(foto);
            g.Children.Add(foto);
            Grid.SetRow(s, 1);
            g.Children.Add(s);
            var t = new Border { Style = (Style)W.FindResource("Tarjeta"), Child = g, Tag = marca };
            tarjetas.Add(t);
            var boton = new Button { Style = (Style)W.FindResource("Hueco"), Content = t };
            System.Windows.Automation.AutomationProperties.SetName(boton, "Aspecto " + a[0]);
            boton.Click += (x, e) => PonAspecto(n);
            u.Children.Add(boton);
        }
        hoja.Children.Add(u);
        if (mio != null)
        {
            var g = new Button { Content = "Guardar lo de ahora como «Mi aspecto»", Style = (Style)W.FindResource("Boton"), HorizontalAlignment = HorizontalAlignment.Left, Margin = new Thickness(0, 8, 0, 0) };
            g.Click += (x, e) => { GuardaMio(); Abre(pagina); };
            hoja.Children.Add(g);
        }
        var b = Bloque("LO MÁS IMPORTANTE");
        foreach (string c in new[] { "CALIDAD", "HZ", "PANTALLA_COMPLETA", "effects" })
        {
            Opcion o = Datos.Todas.First(x => x.Clave == c);
            b.Children.Add(Fila(o.Titulo, o.Texto, o.AlMomento, Control(o), b.Children.Count > 0));
            o.Pinta();
        }
        b = Bloque("TECLAS DENTRO DEL JUEGO");
        b.Children.Add(new TextBlock { Margin = new Thickness(20, 14, 20, 14), Foreground = C("Gris"), FontSize = 13, LineHeight = 22, TextWrapping = TextWrapping.Wrap,
            Text = "F1 menú rápido   ·   F3 efectos sí/no   ·   F5 guardar rápido   ·   F8 cargar rápido   ·   F9 informe de un fallo   ·   F11 pantalla completa" });
    }

    void Archivos()
    {
        var b = Bloque("CARPETAS");
        var w = new WrapPanel { Margin = new Thickness(14, 12, 14, 12) };
        foreach (string[] x in new[] { new[] { "Registros", Path.Combine(carpeta, "logs") }, new[] { "Partidas grabadas", Path.Combine(carpeta, "grabaciones") }, new[] { "Texturas", Path.Combine(carpeta, "texturas") }, new[] { "Carpeta del juego", raiz } })
        {
            string ruta = x[1];
            var c = new Button { Content = x[0], Style = (Style)W.FindResource("Boton"), Margin = new Thickness(6) };
            c.Click += (s, e) => { if (Directory.Exists(ruta)) Process.Start("explorer.exe", "\"" + ruta + "\""); else Dice("Esa carpeta todavía no existe."); };
            w.Children.Add(c);
        }
        b.Children.Add(w);
    }

    // --- las teclas ---
    static readonly Dictionary<string, string> Espanol = new Dictionary<string, string> { { "Space", "Espacio" }, { "Key 87", "+ (núm.)" }, { "Key 86", "- (núm.)" }, { "Key 85", "* (núm.)" }, { "Key 84", "/ (núm.)" }, // sin nombre en el juego: van por número
        { "Enter", "Intro" }, { "Keypad Enter", "Intro (núm.)" }, { "Left Shift", "Mayús izq." }, { "Right Shift", "Mayús der." }, { "Left Ctrl", "Ctrl izq." }, { "Right Ctrl", "Ctrl der." }, { "Left Alt", "Alt izq." }, { "Right Alt", "Alt Gr" },
        { "Backspace", "Retroceso" }, { "Up", "↑" }, { "Down", "↓" }, { "Left", "←" }, { "Right", "→" }, { "Left Mouse", "Clic izq." }, { "Right Mouse", "Clic der." }, { "Middle Mouse", "Clic central" }, { "Mouse X1", "Ratón 4" }, { "Mouse X2", "Ratón 5" }, { "Wheel Up", "Rueda arriba" }, { "Wheel Down", "Rueda abajo" }, { "none", "—" } };
    static string Bonito(string v) { return string.Join("  /  ", v.Split(',').Select(x => { string s; x = x.Trim(); return Espanol.TryGetValue(x, out s) ? s : x; })); }

    void PaginaTeclas()
    {
        if (!File.Exists(Path.Combine(carpeta, "keys.ini")))
        {
            Bloque(null).Children.Add(new TextBlock { Margin = new Thickness(20), Foreground = C("Gris"), Text = "Abre el juego una vez: entonces se crea el archivo de teclas y salen aquí." });
            return;
        }
        StackPanel b = null;
        foreach (string[] t in Teclas)
        {
            if (t[1] == "") { b = Bloque(t[0]); continue; }
            string clave = "keys:" + t[0];
            var c = new Button { Style = (Style)W.FindResource("Boton"), MinWidth = 190, Content = Bonito(valores[clave]), ToolTip = "Haz clic y pulsa la tecla o el botón del ratón. Supr la deja vacía, Esc cancela." };
            c.Click += (s, e) =>
            {
                if (esperando != null) esperando.Content = Bonito(valores[esperandoClave]);
                esperando = c; esperandoClave = clave;
                c.Content = "Pulsa una tecla…";
            };
            b.Children.Add(Fila(t[1], null, false, c, b.Children.Count > 0));
        }
    }
    void Asigna(string nombre)
    {
        Button c = esperando; string clave = esperandoClave;
        esperando = null;
        if (nombre != null)
        {
            string otra = nombre == "none" ? null : Teclas.Where(t => t[1] != "" && "keys:" + t[0] != clave && valores["keys:" + t[0]].Split(',').Any(x => x.Trim() == nombre)).Select(t => t[1]).FirstOrDefault();
            Pon(clave, nombre);
            if (otra != null) { Guarda(); Dice("Ojo: esa tecla también está en «" + otra + "»."); }
        }
        c.Content = Bonito(valores[clave]);
    }
    void TeclaPulsada(object s, KeyEventArgs e)
    {
        if (e.Key == Key.Escape && grande.Visibility == Visibility.Visible) { e.Handled = true; Amplia(false); return; }
        if (esperando == null) return;
        e.Handled = true;
        Key k = e.Key == Key.System ? e.SystemKey : e.Key;
        if (k == Key.Escape) { Asigna(null); return; }
        if (k == Key.Delete) { Asigna("none"); return; }
        string n = Nombre(k);
        if (n != null) Asigna(n); else Dice("Esa tecla no se puede usar.");
    }
    void RatonPulsado(object s, MouseButtonEventArgs e)
    {
        if (esperando == null) return;
        e.Handled = true;
        Asigna(e.ChangedButton == MouseButton.Left ? "Left Mouse" : e.ChangedButton == MouseButton.Right ? "Right Mouse" : e.ChangedButton == MouseButton.Middle ? "Middle Mouse" : e.ChangedButton == MouseButton.XButton1 ? "Mouse X1" : "Mouse X2");
    }
    void RuedaMovida(object s, MouseWheelEventArgs e)
    {
        if (esperando == null) return;
        e.Handled = true;
        Asigna(e.Delta > 0 ? "Wheel Up" : "Wheel Down");
    }
    static string Nombre(Key k) // como las llama el juego
    {
        if (k >= Key.A && k <= Key.Z) return k.ToString();
        if (k >= Key.D0 && k <= Key.D9) return k.ToString().Substring(1);
        if (k >= Key.NumPad0 && k <= Key.NumPad9) return "Keypad " + k.ToString().Substring(6);
        switch (k)
        {
            case Key.Space: return "Space"; case Key.Enter: return "Enter"; case Key.Tab: return "Tab"; case Key.Back: return "Backspace";
            case Key.LeftShift: return "Left Shift"; case Key.RightShift: return "Right Shift"; case Key.LeftCtrl: return "Left Ctrl"; case Key.RightCtrl: return "Right Ctrl";
            case Key.LeftAlt: return "Left Alt"; case Key.RightAlt: return "Right Alt"; case Key.Up: return "Up"; case Key.Down: return "Down"; case Key.Left: return "Left"; case Key.Right: return "Right";
            case Key.Insert: return "Insert"; case Key.Home: return "Home"; case Key.End: return "End"; case Key.PageUp: return "PageUp"; case Key.PageDown: return "PageDown"; case Key.CapsLock: return "CapsLock";
            case Key.Add: return "Key 87"; case Key.Subtract: return "Key 86"; case Key.Multiply: return "Key 85"; case Key.Divide: return "Key 84"; case Key.OemComma: return "Comma"; case Key.OemPeriod: return "Period";
            case Key.F4: return "F4"; case Key.F6: return "F6"; case Key.F7: return "F7"; case Key.F10: return "F10"; case Key.F12: return "F12";
        }
        return null;
    }

    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int n);
    public void TraeLaOtra()
    {
        int yo = Process.GetCurrentProcess().Id;
        foreach (var p in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))
            if (p.Id != yo && p.MainWindowHandle != IntPtr.Zero) { ShowWindow(p.MainWindowHandle, 9); SetForegroundWindow(p.MainWindowHandle); }
    }

    public int Foto(string archivo, int n)
    {
        ((RadioButton)menu.Children[n]).IsChecked = true;
        var c = (FrameworkElement)W.Content;
        W.Content = null;
        var marco = new Border { Child = c, Background = W.Background, Width = 1400, Height = archivo.Contains("larga") ? 2400 : 860 };
        TextElementFont(marco);
        marco.Resources = W.Resources;
        var limite = DateTime.Now.AddSeconds(100); // que lleguen las fotos del juego
        do { var f = new DispatcherFrame(); var t = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(700) }; t.Tick += (s, e) => { t.Stop(); f.Continue = false; }; t.Start(); Dispatcher.PushFrame(f); } while (fotografo.Ocupado && DateTime.Now < limite);
        if (archivo.Contains("grande")) Amplia(true);
        Coloca(marco.Width);
        marco.Measure(new Size(marco.Width, marco.Height)); marco.Arrange(new Rect(0, 0, marco.Width, marco.Height)); marco.UpdateLayout();
        marco.Dispatcher.Invoke(new Action(() => { }), DispatcherPriority.ContextIdle);
        var r = new RenderTargetBitmap((int)marco.Width, (int)marco.Height, 96, 96, PixelFormats.Pbgra32);
        r.Render(marco);
        var png = new PngBitmapEncoder(); png.Frames.Add(BitmapFrame.Create(r));
        using (var f = File.Create(archivo)) png.Save(f);
        return 0;
    }
    static void TextElementFont(Border b) { System.Windows.Documents.TextElement.SetFontFamily(b, new FontFamily("Segoe UI")); }
}

static class Xaml
{
    public const string Texto = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
 Title='Cuestión de Honor - Configurador' Width='1400' Height='880' MinWidth='900' MinHeight='560' WindowStartupLocation='CenterScreen' Background='#0B0C0F' FontFamily='Segoe UI' UseLayoutRounding='True' TextOptions.TextFormattingMode='Display'>
<Window.Resources>
 <SolidColorBrush x:Key='Texto' Color='#F1EFEA'/><SolidColorBrush x:Key='Gris' Color='#9A9CA5'/><SolidColorBrush x:Key='Linea' Color='#26282F'/><SolidColorBrush x:Key='Fondo2' Color='#16181D'/><SolidColorBrush x:Key='Oro' Color='#E0AE55'/><SolidColorBrush x:Key='Rojo' Color='#C2361F'/>
 <Style x:Key='Foco'><Setter Property='Control.Template'><Setter.Value><ControlTemplate><Rectangle Stroke='#E0AE55' StrokeThickness='1.5' RadiusX='8' RadiusY='8' Margin='-3'/></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Grupo' TargetType='TextBlock'><Setter Property='Foreground' Value='{StaticResource Oro}'/><Setter Property='FontSize' Value='11.5'/><Setter Property='FontWeight' Value='SemiBold'/><Setter Property='Margin' Value='4,22,0,9'/></Style>
 <Style x:Key='Caja' TargetType='Border'><Setter Property='Background' Value='{StaticResource Fondo2}'/><Setter Property='BorderBrush' Value='{StaticResource Linea}'/><Setter Property='BorderThickness' Value='1'/><Setter Property='CornerRadius' Value='10'/></Style>
 <Style x:Key='Tarjeta' TargetType='Border' BasedOn='{StaticResource Caja}'><Setter Property='BorderThickness' Value='1.5'/><Style.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter Property='Background' Value='#1D2027'/></Trigger></Style.Triggers></Style>
 <Style x:Key='Hueco' TargetType='Button'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Cursor' Value='Hand'/><Setter Property='Margin' Value='6'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Button'><ContentPresenter/></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Menu' TargetType='RadioButton'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Cursor' Value='Hand'/><Setter Property='Foreground' Value='{StaticResource Gris}'/><Setter Property='FontSize' Value='14.5'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='RadioButton'>
  <Border x:Name='F' CornerRadius='8' Background='Transparent' Margin='12,2' Height='42'><Grid><Border x:Name='R' Width='3' Height='20' CornerRadius='2' HorizontalAlignment='Left' Background='{StaticResource Rojo}' Visibility='Hidden'/>
  <StackPanel Orientation='Horizontal' Margin='16,0,0,0' VerticalAlignment='Center'><TextBlock Text='{TemplateBinding Tag}' FontFamily='Segoe MDL2 Assets' FontSize='16' Width='32' VerticalAlignment='Center'/><ContentPresenter VerticalAlignment='Center'/></StackPanel></Grid></Border>
  <ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter TargetName='F' Property='Background' Value='#181A20'/><Setter Property='Foreground' Value='{StaticResource Texto}'/></Trigger><Trigger Property='IsChecked' Value='True'><Setter TargetName='F' Property='Background' Value='#1F2229'/><Setter TargetName='R' Property='Visibility' Value='Visible'/><Setter Property='Foreground' Value='{StaticResource Texto}'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Interruptor' TargetType='CheckBox'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Cursor' Value='Hand'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='CheckBox'>
  <Border x:Name='F' Width='46' Height='25' CornerRadius='12.5' Background='#33363F'><Ellipse x:Name='P' Width='19' Height='19' Fill='#C9CBD2' HorizontalAlignment='Left' Margin='3,0'/></Border>
  <ControlTemplate.Triggers><Trigger Property='IsChecked' Value='True'><Setter TargetName='F' Property='Background' Value='{StaticResource Rojo}'/><Setter TargetName='P' Property='HorizontalAlignment' Value='Right'/><Setter TargetName='P' Property='Fill' Value='White'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Boton' TargetType='Button'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Cursor' Value='Hand'/><Setter Property='Foreground' Value='{StaticResource Texto}'/><Setter Property='FontSize' Value='13.5'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Button'>
  <Border x:Name='F' Background='#23262E' BorderBrush='#33363F' BorderThickness='1' CornerRadius='7' Padding='16,8'><ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/></Border><ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter TargetName='F' Property='Background' Value='#2E323C'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Jugar' TargetType='Button' BasedOn='{StaticResource Boton}'><Setter Property='FontSize' Value='16'/><Setter Property='FontWeight' Value='Bold'/><Setter Property='Foreground' Value='White'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Button'>
  <Border x:Name='F' Background='{StaticResource Rojo}' CornerRadius='8' Padding='42,11'><ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/></Border><ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter TargetName='F' Property='Background' Value='#DB4329'/></Trigger><Trigger Property='IsEnabled' Value='False'><Setter TargetName='F' Property='Background' Value='#33363F'/><Setter Property='Foreground' Value='#9A9CA5'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Ficha' TargetType='RadioButton'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Cursor' Value='Hand'/><Setter Property='Foreground' Value='{StaticResource Gris}'/><Setter Property='FontSize' Value='12.5'/><Setter Property='Margin' Value='0,0,6,6'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='RadioButton'><Border x:Name='F' CornerRadius='14' Background='#16181D' BorderBrush='#33363F' BorderThickness='1' Padding='12,5'><ContentPresenter/></Border><ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter Property='Foreground' Value='{StaticResource Texto}'/></Trigger><Trigger Property='IsChecked' Value='True'><Setter TargetName='F' Property='BorderBrush' Value='{StaticResource Oro}'/><Setter Property='Foreground' Value='{StaticResource Texto}'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Vacio' TargetType='RepeatButton'><Setter Property='Focusable' Value='False'/><Setter Property='IsTabStop' Value='False'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='RepeatButton'><Border Background='Transparent'/></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Lleno' TargetType='RepeatButton' BasedOn='{StaticResource Vacio}'><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='RepeatButton'><Grid Background='Transparent'><Border Height='4' CornerRadius='2' Background='{StaticResource Rojo}'/></Grid></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Barra' TargetType='Slider'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='IsMoveToPointEnabled' Value='True'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Slider'><Grid Height='26' Background='Transparent'><Border Height='4' CornerRadius='2' Background='#33363F'/>
  <Track x:Name='PART_Track'><Track.DecreaseRepeatButton><RepeatButton Style='{StaticResource Lleno}' Command='Slider.DecreaseLarge'/></Track.DecreaseRepeatButton><Track.IncreaseRepeatButton><RepeatButton Style='{StaticResource Vacio}' Command='Slider.IncreaseLarge'/></Track.IncreaseRepeatButton>
  <Track.Thumb><Thumb><Thumb.Template><ControlTemplate><Ellipse Width='17' Height='17' Fill='#F1EFEA' Cursor='Hand'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></Grid></ControlTemplate></Setter.Value></Setter></Style>
 <Style x:Key='Lista' TargetType='ComboBox'><Setter Property='FocusVisualStyle' Value='{StaticResource Foco}'/><Setter Property='Foreground' Value='{StaticResource Texto}'/><Setter Property='FontSize' Value='13.5'/><Setter Property='Height' Value='36'/><Setter Property='Cursor' Value='Hand'/><Setter Property='MaxDropDownHeight' Value='420'/>
  <Setter Property='ItemContainerStyle'><Setter.Value><Style TargetType='ComboBoxItem'><Setter Property='Foreground' Value='{StaticResource Texto}'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='ComboBoxItem'><Border x:Name='F' Padding='13,8' Background='Transparent' CornerRadius='5'><ContentPresenter/></Border><ControlTemplate.Triggers><Trigger Property='IsSelected' Value='True'><Setter Property='Foreground' Value='{StaticResource Oro}'/></Trigger><Trigger Property='IsHighlighted' Value='True'><Setter TargetName='F' Property='Background' Value='#31353F'/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style></Setter.Value></Setter>
  <Setter Property='Template'><Setter.Value><ControlTemplate TargetType='ComboBox'><Grid><ToggleButton Focusable='False' ClickMode='Press' IsChecked='{Binding IsDropDownOpen, Mode=TwoWay, RelativeSource={RelativeSource TemplatedParent}}'><ToggleButton.Template><ControlTemplate TargetType='ToggleButton'><Border x:Name='F' Background='#23262E' BorderBrush='#33363F' BorderThickness='1' CornerRadius='7'><TextBlock Text='&#xE70D;' FontFamily='Segoe MDL2 Assets' FontSize='10' Foreground='#9A9CA5' HorizontalAlignment='Right' VerticalAlignment='Center' Margin='0,0,13,0'/></Border><ControlTemplate.Triggers><Trigger Property='IsMouseOver' Value='True'><Setter TargetName='F' Property='Background' Value='#2E323C'/></Trigger></ControlTemplate.Triggers></ControlTemplate></ToggleButton.Template></ToggleButton>
  <ContentPresenter IsHitTestVisible='False' Content='{TemplateBinding SelectionBoxItem}' Margin='14,0,32,0' VerticalAlignment='Center'/>
  <Popup x:Name='PART_Popup' AllowsTransparency='True' Placement='Bottom' IsOpen='{TemplateBinding IsDropDownOpen}' Focusable='False' PopupAnimation='Fade'><Border Background='#23262E' BorderBrush='#3B3F4A' BorderThickness='1' CornerRadius='8' Margin='0,4,0,0' Padding='4' MinWidth='{TemplateBinding ActualWidth}' MaxHeight='{TemplateBinding MaxDropDownHeight}'><ScrollViewer VerticalScrollBarVisibility='Auto'><ItemsPresenter KeyboardNavigation.DirectionalNavigation='Contained'/></ScrollViewer></Border></Popup></Grid></ControlTemplate></Setter.Value></Setter></Style>
 <Style TargetType='ScrollBar'><Setter Property='Width' Value='9'/><Setter Property='MinWidth' Value='9'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='ScrollBar'><Track x:Name='PART_Track' IsDirectionReversed='True'><Track.DecreaseRepeatButton><RepeatButton Style='{StaticResource Vacio}' Command='ScrollBar.PageUpCommand'/></Track.DecreaseRepeatButton><Track.IncreaseRepeatButton><RepeatButton Style='{StaticResource Vacio}' Command='ScrollBar.PageDownCommand'/></Track.IncreaseRepeatButton><Track.Thumb><Thumb><Thumb.Template><ControlTemplate><Border CornerRadius='4' Background='#3B3F4A' Margin='1,2'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></ControlTemplate></Setter.Value></Setter></Style>
 <Style TargetType='ToolTip'><Setter Property='Background' Value='#23262E'/><Setter Property='Foreground' Value='#F1EFEA'/><Setter Property='BorderBrush' Value='#3B3F4A'/><Setter Property='Padding' Value='10,6'/></Style>
</Window.Resources>
<Grid>
 <Grid.ColumnDefinitions><ColumnDefinition Width='232'/><ColumnDefinition/></Grid.ColumnDefinitions>
 <Border Background='#121317' BorderBrush='#1F2127' BorderThickness='0,0,1,0'>
  <DockPanel><StackPanel DockPanel.Dock='Top' Margin='28,30,20,26'><Border Width='46' Height='46' Background='{StaticResource Rojo}' CornerRadius='6' HorizontalAlignment='Left' Margin='0,0,0,16'><TextBlock Text='榮' FontFamily='Microsoft YaHei, SimSun, Microsoft JhengHei' FontSize='28' FontWeight='Bold' Foreground='#FBEFE2' HorizontalAlignment='Center' VerticalAlignment='Center'/></Border><TextBlock Text='JET LI' FontSize='12' Foreground='{StaticResource Oro}' FontWeight='SemiBold'/><TextBlock Text='Cuestión de Honor' FontSize='19' Foreground='{StaticResource Texto}' FontWeight='Bold' Margin='0,2,0,0'/><TextBlock Text='Definitive Edition' FontSize='12.5' Foreground='{StaticResource Gris}' Margin='0,3,0,0'/></StackPanel><StackPanel x:Name='Menu'/></DockPanel>
 </Border>
 <Grid Grid.Column='1'>
  <Grid.RowDefinitions><RowDefinition Height='Auto'/><RowDefinition/><RowDefinition Height='Auto'/></Grid.RowDefinitions>
  <StackPanel Margin='38,30,38,4'><TextBlock x:Name='Titulo' FontSize='27' FontWeight='Bold' Foreground='{StaticResource Texto}'/><TextBlock x:Name='Subtitulo' FontSize='13.5' Foreground='{StaticResource Gris}' Margin='0,4,0,0'/></StackPanel>
  <Grid Grid.Row='1'><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width='Auto'/></Grid.ColumnDefinitions>
   <ScrollViewer x:Name='Rollo' VerticalScrollBarVisibility='Auto' Focusable='False'><StackPanel x:Name='Hoja' Margin='38,0,28,28' MaxWidth='1080'/></ScrollViewer>
   <Border x:Name='Panel' Grid.Column='1' Width='500' Margin='0,20,32,0' VerticalAlignment='Top'/></Grid>
  <Border Grid.Row='2' Background='#121317' BorderBrush='#1F2127' BorderThickness='0,1,0,0' Padding='38,14,38,14'><DockPanel><Button x:Name='Jugar' DockPanel.Dock='Right' Style='{StaticResource Jugar}' Content='JUGAR'/><Button x:Name='Restaurar' DockPanel.Dock='Right' Style='{StaticResource Boton}' Content='Restaurar' Margin='0,0,12,0'/><TextBlock x:Name='Estado' Foreground='{StaticResource Gris}' FontSize='13' VerticalAlignment='Center' TextWrapping='Wrap' Margin='0,0,16,0'/></DockPanel></Border>
 </Grid>
 <Border x:Name='Grande' Grid.ColumnSpan='2' Background='#F2060709' Padding='40,30' Visibility='Collapsed'/>
</Grid>
</Window>";
}
