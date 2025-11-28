import dash
import cloudscraper
from dash import html, dcc, Input, Output, State, dash_table
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import requests
from bs4 import BeautifulSoup
from datetime import datetime
import io


# --- 1. MUTFAK (Veri Çekme - Onur Market) ---
def onur_market_verilerini_cek():
    gida = {
        "Sebze & Meyve": {
            "Carliston Biber": "https://www.onurmarket.com/biber-carliston-kg--8101",
            "Kuru Soğan": "https://www.onurmarket.com/sogan-kuru-dokme-kg--8102",
            "Domates": "https://www.onurmarket.com/domates-kg--8126",
            "Muz": "https://www.onurmarket.com/ithal-muz-kg",
            "Patlıcan": "https://www.onurmarket.com/patlican-kemer-kg"
        },
        "Temel Gıda": {
            "Ayçiçek Yağı": "https://www.onurmarket.com/-komili-aycicek-pet-4-lt--69469",
            "Çay": "https://www.onurmarket.com/-caykur-tiryaki-1000-gr--3947",
            "Salça": "https://www.onurmarket.com/-tat-salca-cam-710-gr--7612"
        }
    }

    data_list = []
    bugun_tarih = datetime.today().strftime('%Y-%m-%d')

    # Cloudscraper: Tarayıcı taklidi yapan özel araç
    # delay: İstekler arası bekleme süresi koyar ki robot sanmasınlar
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'chrome',
            'platform': 'windows',
            'desktop': True
        }
    )

    for kategori, urunler in gida.items():
        for urun_adi, url in urunler.items():
            try:
                # requests.get yerine scraper.get kullanıyoruz
                sayfa = scraper.get(url, timeout=15)

                if sayfa.status_code == 200:
                    html_sayfa = BeautifulSoup(sayfa.content, "html.parser")
                    fiyat_tag = html_sayfa.find("span", class_="spanFiyat")

                    if fiyat_tag:
                        fiyat_text = fiyat_tag.get_text(strip=True)
                        # Temizlik işlemleri
                        fiyat = float(fiyat_text.replace('₺', '').replace('TL', '').replace('.', '').replace(',', '.'))
                        urun_isim = urun_adi
                    else:
                        fiyat = None
                        urun_isim = urun_adi
                        print(f"Fiyat etiketi bulunamadı: {urun_adi}")  # Loglara hata basar
                else:
                    fiyat = None
                    urun_isim = urun_adi
                    print(f"Sayfa açılmadı ({sayfa.status_code}): {urun_adi}")  # Loglara hata basar
            except Exception as e:
                fiyat = None
                urun_isim = urun_adi
                print(f"Hata oluştu ({urun_adi}): {str(e)}")  # Loglara hata basar

            if fiyat:
                data_list.append({"Kategori": kategori, "Ürün": urun_isim, "Fiyat": fiyat, "Tarih": bugun_tarih})

    return pd.DataFrame(data_list)


# --- 2. SALON (Arayüz Tasarımı) ---
app = dash.Dash(__name__,
                external_stylesheets=[dbc.themes.LUX, "https://use.fontawesome.com/releases/v5.15.4/css/all.css"])
server = app.server
app.title = "Fiyat Analiz Pro"

custom_styles = {
    "gradient-header": {
        "background": "linear-gradient(90deg, rgba(2,0,36,1) 0%, rgba(9,9,121,1) 35%, rgba(0,212,255,1) 100%)",
        "color": "white",
        "padding": "20px",
        "borderRadius": "0 0 15px 15px",
        "boxShadow": "0 4px 15px rgba(0,0,0,0.2)"
    },
    "card-shadow": {
        "boxShadow": "0 4px 8px 0 rgba(0,0,0,0.1)",
        "borderRadius": "12px",
        "border": "none"
    }
}

app.layout = dbc.Container([

    # Header
    dbc.Row([
        dbc.Col([
            html.Div([
                html.H1([html.I(className="fas fa-chart-line me-3"), "Market Fiyat Radar 4.0"], className="fw-bold"),
                html.P("Anlık Veri Analizi ve Otomasyon Sistemi", className="lead mb-0")
            ], style=custom_styles["gradient-header"])
        ])
    ], className="mb-5"),

    dcc.Store(id='stored-data'),
    dcc.Download(id="download-excel"),

    # 🌟 SİHİRLİ BİLEŞEN: Tetikleyici (Interval)
    # Bu bileşen buton basılınca aktif olacak ve scraping'i başlatacak
    dcc.Interval(id='trigger-scraping', interval=500, n_intervals=0, max_intervals=0, disabled=True),

    # Kontrol Paneli
    dbc.Row([
        dbc.Col([
            dbc.Button(
                [html.I(className="fas fa-rocket me-2"), "Analizi Başlat"],
                id="btn-start", color="primary", size="lg", className="w-100 shadow-sm rounded-pill"
            ),

            # 🌟 YENİ: Progress Bar Alanı (Başlangıçta Gizli)
            html.Div(id="progress-container", children=[
                html.Br(),
                html.P("Veriler marketlerden toplanıyor, lütfen bekleyiniz...",
                       className="text-center text-muted animated-text"),
                dbc.Progress(value=100, color="info", striped=True, animated=True, style={"height": "20px"}),
            ], style={"display": "none"}, className="mt-4 fade-in"),

        ], width={"size": 6, "offset": 3})
    ], className="mb-4"),

    # Sonuç Alanı
    dbc.Fade([
        dbc.Row(id="stats-container", className="mb-4"),

        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([html.I(className="fas fa-chart-bar me-2"), "Fiyat Dağılımı"],
                                   className="fw-bold bg-white"),
                    dbc.CardBody(dcc.Graph(id="price-graph", config={'displayModeBar': False}))
                ], style=custom_styles["card-shadow"])
            ], md=6, className="mb-3"),

            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        dbc.Row([
                            dbc.Col([html.I(className="fas fa-table me-2"), "Detaylı Liste"]),
                            dbc.Col(dbc.Button("Excel İndir", id="btn-dl", size="sm", color="success", outline=True),
                                    width="auto")
                        ], align="center")
                    ], className="fw-bold bg-white"),

                    dbc.CardBody(html.Div(id="table-container"))
                ], style=custom_styles["card-shadow"])
            ], md=6)
        ])
    ], id="fade-wrapper", is_in=False, style={"transition": "opacity 1000ms ease-in"}),

    # Boşluk (Hata veren yer düzeltildi)
    html.Div(className="py-5")

], fluid=True, style={"backgroundColor": "#f4f7f6", "minHeight": "100vh"})


# --- 3. GARSON (Callbackler) ---

# A) Butona basılınca Progress Bar'ı aç ve Tetikleyiciyi Çalıştır
@app.callback(
    [Output("progress-container", "style"),
     Output("btn-start", "disabled"),
     Output("trigger-scraping", "max_intervals"),
     Output("trigger-scraping", "disabled")],
    Input("btn-start", "n_clicks"),
    prevent_initial_call=True
)
def start_process(n_clicks):
    # Progress Bar: GÖSTER (block), Buton: PASİF, Interval: 1 KERE ÇALIŞSIN
    return {"display": "block"}, True, 1, False


# B) Tetikleyici (Interval) çalışınca Veriyi Çek, Progress Bar'ı Kapat
@app.callback(
    [Output("stored-data", "data"),
     Output("stats-container", "children"),
     Output("price-graph", "figure"),
     Output("table-container", "children"),
     Output("fade-wrapper", "is_in"),
     Output("progress-container", "style", allow_duplicate=True),  # Aynı output'u tekrar kullandığımız için
     Output("btn-start", "disabled", allow_duplicate=True)],
    Input("trigger-scraping", "n_intervals"),
    prevent_initial_call=True
)
def run_scraping(n_intervals):
    # Veriyi Çek
    df = onur_market_verilerini_cek()

    # Progress Bar'ı Gizle, Butonu Aktif Et
    hide_progress = {"display": "none"}

    if df.empty:
        return dash.no_update, dbc.Alert("Veri çekilemedi!", color="danger"), {}, "Veri Yok", True, hide_progress, False

    # İstatistikler
    avg = df["Fiyat"].mean()
    mx = df["Fiyat"].max()
    most_exp = df.loc[df["Fiyat"].idxmax()]["Ürün"]

    cards = [
        dbc.Col(dbc.Card([dbc.CardBody(
            [html.H6("ORTALAMA", className="text-muted small"), html.H3(f"₺{avg:.2f}", className="text-primary")])],
                         style=custom_styles["card-shadow"],
                         className="text-center h-100 border-start border-5 border-primary"), width=4),
        dbc.Col(dbc.Card([dbc.CardBody(
            [html.H6("TOPLAM", className="text-muted small"), html.H3(len(df), className="text-success")])],
                         style=custom_styles["card-shadow"],
                         className="text-center h-100 border-start border-5 border-success"), width=4),
        dbc.Col(dbc.Card([dbc.CardBody(
            [html.H6("EN PAHALI", className="text-muted small"), html.H3(f"₺{mx:.0f}", className="text-danger"),
             html.Small(most_exp)])], style=custom_styles["card-shadow"],
                         className="text-center h-100 border-start border-5 border-danger"), width=4),
    ]

    fig = px.bar(df, x="Ürün", y="Fiyat", color="Fiyat", title="Fiyat Analizi", template="plotly_white",
                 color_continuous_scale="Bluered")
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', margin=dict(t=30, l=0, r=0, b=0))

    table = dash_table.DataTable(
        data=df.to_dict('records'),
        columns=[{"name": i, "id": i} for i in ["Kategori", "Ürün", "Fiyat"]],
        style_header={'backgroundColor': '#2c3e50', 'color': 'white', 'fontWeight': 'bold'},
        style_cell={'textAlign': 'left', 'padding': '10px'},
        page_size=6
    )

    return df.to_dict('records'), cards, fig, table, True, hide_progress, False


# C) Excel İndirme
@app.callback(
    Output("download-excel", "data"),
    Input("btn-dl", "n_clicks"),
    State("stored-data", "data"),
    prevent_initial_call=True
)
def download(n, data):
    if not data: return dash.no_update
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return dcc.send_bytes(output.getvalue(), "market_analiz.xlsx")


if __name__ == "__main__":
    app.run(debug=True)