//+------------------------------------------------------------------+
//| OroBot.mq5 — robot del oro para MetaTrader 5 (Tickmill)          |
//| Bot del oro · motor-glosas-hus · mercados/oro/metatrader · 01-12-2026
//|                                                                  |
//| VA EN CUENTA DEMO. En una cuenta real no abre nada, salvo que en |
//| los ajustes se ponga «Permitir cuenta real» (decide Yesid, G-66).|
//|                                                                  |
//| DOS REGLAS (se escoge en «Regla»):                               |
//|  · Noche: compra a las 19:00 de Nueva York y vende a las 3:00,   |
//|    de lunes a jueves. Es la única pista que dejó la búsqueda de  |
//|    estrategias del 01-12 (guía del bot, sección 15): +2 a +3 pb  |
//|    por noche antes del spread, y solo si el spread de esa hora es|
//|    bajo. El robot lo mide: deja el spread real en spread.csv.    |
//|  · Oro PRO: la misma regla del script de TradingView (Supertrend |
//|    con filtros, stop por ATR y tres objetivos), de 8:00 a 12:00. |
//|    En 17 años no tiene ventaja medida (guía, sección 14).        |
//|                                                                  |
//| QUÉ NO HACE: no predice el precio. Ejecuta una regla y lleva la  |
//| cuenta. Las decisiones con plata las toma una persona.           |
//|                                                                  |
//| ARCHIVOS (carpeta de datos de MT5 → MQL5\Files\OroBot):          |
//|  · operaciones.csv: cada entrada y salida, con el spread.        |
//|  · spread.csv: el precio de compra y venta cada 5 minutos.       |
//|  · senales.csv: cada vuelta del Supertrend en el horario y por   |
//|    qué entró o no (para compararlo con TradingView).             |
//+------------------------------------------------------------------+
#property copyright "motor-glosas-hus · bot del oro"
#property version   "1.00"
#property description "Robot del oro (XAUUSD): «Noche» compra de 19:00 a 3:00 de Nueva York; «Oro PRO» es el Supertrend con filtros del script de TradingView. Va en cuenta demo: en una cuenta real no abre nada salvo que se autorice. No predice el precio: ejecuta una regla."

#include <Trade\Trade.mqh>

enum ENUM_REGLA
  {
   REGLA_NOCHE   = 0, // Noche: compra de 19:00 a 3:00
   REGLA_ORO_PRO = 1, // Oro PRO: Supertrend con filtros
   REGLA_LAS_DOS = 2  // Las dos
  };

enum ENUM_LOTE
  {
   LOTE_RIESGO = 0, // % de riesgo del saldo
   LOTE_FIJO   = 1  // Lote fijo
  };

enum ENUM_TP_UNICO
  {
   TP_UNICO_1 = 1, // TP1
   TP_UNICO_2 = 2, // TP2
   TP_UNICO_3 = 3  // TP3
  };

input group "1 · Qué opera"
input ENUM_REGLA Regla              = REGLA_NOCHE; // Regla
input bool       Activo             = true;        // Activo (falso: no abre nada nuevo)
input bool       PermitirCuentaReal = false;       // Permitir cuenta real (solo con orden de Yesid)

input group "2 · Riesgo"
input double PerdidaMaximaDiaUSD = 200.0; // Pérdida máxima del día, en USD (0 = sin límite)
input double SpreadMaximoUSD     = 0.30;  // Spread máximo para entrar, en USD
input int    DeslizamientoPuntos = 30;    // Deslizamiento máximo, en puntos

input group "3 · Noche: compra de 19:00 a 3:00 de Nueva York"
input int    NocheHoraEntrada   = 19;    // Hora de entrada (Nueva York)
input int    NocheMinutosEspera = 30;    // Minutos que espera un spread bueno
input int    NocheHoraSalida    = 3;     // Hora de salida (Nueva York)
input bool   NocheDomingo       = false; // Entra el domingo
input bool   NocheLunes         = true;  // Entra el lunes
input bool   NocheMartes        = true;  // Entra el martes
input bool   NocheMiercoles     = true;  // Entra el miércoles
input bool   NocheJueves        = true;  // Entra el jueves
input double NocheLote          = 0.01;  // Lote (0,01 = 1 onza)
input double NocheStopUSD       = 30.0;  // Stop de emergencia, USD por onza (0 = sin stop)

input group "4 · Oro PRO: Supertrend con filtros, de 8:00 a 12:00"
input ENUM_TIMEFRAMES ProVelas          = PERIOD_M1;   // Velas
input double          ProStFactor       = 3.0;         // Supertrend · multiplicador
input int             ProStAtr          = 10;          // Supertrend · velas del ATR
input bool            ProUsarEma        = true;        // Filtro: el precio del lado de la EMA
input int             ProEmaLargo       = 200;         // EMA de tendencia
input bool            ProUsarHtf        = true;        // Filtro: tendencia en temporalidad mayor
input ENUM_TIMEFRAMES ProHtf            = PERIOD_M15;  // Temporalidad mayor
input int             ProHtfEma         = 50;          // EMA de la temporalidad mayor
input bool            ProUsarAdx        = false;       // Filtro: ADX de 14 mínimo (apagado desde el 01-12)
input double          ProAdxMinimo      = 20.0;        // ADX mínimo
input bool            ProUsarRsi        = true;        // Filtro: RSI de 14 sin extremos (70 y 30)
input int             ProHoraDesde      = 8;           // Horario desde (Nueva York)
input int             ProHoraHasta      = 12;          // Horario hasta (Nueva York)
input int             ProAtrLargo       = 14;          // ATR del stop · velas
input double          ProAtrMult        = 1.5;         // ATR del stop · multiplicador
input double          ProStopMinAtr     = 0.5;         // Stop mínimo, en ATR
input double          ProR1             = 1.0;         // TP1 en R
input double          ProR2             = 2.0;         // TP2 en R
input double          ProR3             = 3.0;         // TP3 en R
input double          ProParte1Pct      = 33.0;        // % que se cierra en TP1
input double          ProParte2Pct      = 33.0;        // % que se cierra en TP2
input ENUM_TP_UNICO   ProUnSoloObjetivo = TP_UNICO_2;  // Si el lote no se puede partir en tres, todo sale en
input bool            ProMoverAEntrada  = true;        // Después del TP1, stop a la entrada
input bool            ProMoverATp1      = true;        // Después del TP2, stop al TP1
input bool            ProSenalContraria = true;        // Una señal contraria cierra y da la vuelta
input ENUM_LOTE       ProTipoLote       = LOTE_RIESGO; // Lote
input double          ProRiesgoPct      = 1.0;         // Riesgo por operación (% del saldo)
input double          ProLoteFijo       = 0.01;        // Lote fijo

input group "5 · Hora"
input int HorasServidorSobreNY = 7; // Solo en el Probador: horas del servidor sobre Nueva York (Tickmill: 7)

input group "6 · Avisos al celular (app de MetaTrader 5, gratis)"
input bool AvisarAlCelular = true; // Avisar al celular cada entrada y salida

#define MAGIA_NOCHE 26120101
#define MAGIA_PRO   26120110   // un solo objetivo
#define MAGIA_PRO1  26120111   // la parte del TP1
#define MAGIA_PRO2  26120112   // la parte del TP2
#define MAGIA_PRO3  26120113   // la parte del TP3
#define BARRAS      1500
#define CARPETA     "OroBot"
#define ENC_OPER    "hora_ny;regla;tipo;lado;lote;precio;sl;tp;spread_usd;resultado_usd;motivo;ticket"

CTrade   trade;
bool     g_puedeOperar     = false;
string   g_motivoNoOpera   = "";
string   g_motivoCierre    = "";
datetime g_ultimaVelaPro   = 0;
datetime g_ultimoSpreadLog = 0;
datetime g_ultimoIntentoCierre = 0;
datetime g_ultimaRevisionPerdida = 0;
string   g_estado          = "";
bool     g_avisoInicial    = false;

// Aviso al celular por la app de MetaTrader 5 (Herramientas → Opciones → Notificaciones, con el MetaQuotes ID
// del celular). Es gratis. MetaTrader deja hasta 255 caracteres y no más de 10 avisos por minuto.
void Avisar(string texto)
  {
   Print("OroBot: ", texto);
   if(!AvisarAlCelular || MQLInfoInteger(MQL_TESTER) || !TerminalInfoInteger(TERMINAL_NOTIFICATIONS_ENABLED))
      return;
   string t = "OroBot · " + texto;
   if(StringLen(t) > 255)
      t = StringSubstr(t, 0, 255);
   if(!SendNotification(t))
      PrintFormat("OroBot: no se pudo mandar el aviso al celular (error %d).", GetLastError());
  }

//+------------------------------------------------------------------+
//| La hora de Nueva York                                            |
//+------------------------------------------------------------------+
// El domingo número n de un mes, a una hora UTC.
datetime DomingoNumero(int anio, int mes, int n, int horaUtc)
  {
   MqlDateTime s;
   ZeroMemory(s);
   s.year = anio;
   s.mon  = mes;
   s.day  = 1;
   datetime primero = StructToTime(s);
   MqlDateTime t;
   TimeToStruct(primero, t);
   int hastaDomingo = (7 - t.day_of_week) % 7;   // day_of_week: 0 = domingo
   return (datetime)((long)primero + (long)(hastaDomingo + 7 * (n - 1)) * 86400 + (long)horaUtc * 3600);
  }

// Horario de verano de Estados Unidos: del segundo domingo de marzo (2:00, o sea 7:00 UTC)
// al primer domingo de noviembre (2:00 de verano, o sea 6:00 UTC).
bool VeranoEEUU(datetime gmt)
  {
   MqlDateTime t;
   TimeToStruct(gmt, t);
   datetime inicio = DomingoNumero(t.year, 3, 2, 7);
   datetime fin    = DomingoNumero(t.year, 11, 1, 6);
   return (gmt >= inicio && gmt < fin);
  }

// En la cuenta: la hora GMT del PC con el horario de verano de Estados Unidos.
// En el Probador: la hora del servidor menos HorasServidorSobreNY.
datetime AhoraNY()
  {
   if(MQLInfoInteger(MQL_TESTER))
      return (datetime)((long)TimeCurrent() - (long)HorasServidorSobreNY * 3600);
   datetime gmt = TimeGMT();
   return (datetime)((long)gmt - (long)(VeranoEEUU(gmt) ? 4 : 5) * 3600);
  }

int SegundosServidorSobreNY()
  {
   if(MQLInfoInteger(MQL_TESTER))
      return HorasServidorSobreNY * 3600;
   double dif = (double)((long)TimeTradeServer() - (long)AhoraNY());
   return (int)(MathRound(dif / 3600.0) * 3600);
  }

int DiaNY(datetime ny)        // aaaammdd
  {
   MqlDateTime t;
   TimeToStruct(ny, t);
   return t.year * 10000 + t.mon * 100 + t.day;
  }

int MinutoNY(datetime ny)
  {
   MqlDateTime t;
   TimeToStruct(ny, t);
   return t.hour * 60 + t.min;
  }

int DiaSemanaNY(datetime ny)  // 0 = domingo
  {
   MqlDateTime t;
   TimeToStruct(ny, t);
   return t.day_of_week;
  }

// El día de trading empieza a las 17:00 de Nueva York (el corte diario del oro).
int DiaDeTrading(datetime ny)
  {
   return DiaNY((datetime)((long)ny + 7 * 3600));
  }

string TextoNY(datetime ny)
  {
   return TimeToString(ny, TIME_DATE | TIME_MINUTES);
  }

//+------------------------------------------------------------------+
//| Precios, lotes y posiciones                                      |
//+------------------------------------------------------------------+
double Precio(double p)
  {
   return NormalizeDouble(p, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS));
  }

double SpreadUSD()
  {
   return SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
  }

double PasoLote()
  {
   double paso = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   return paso > 0 ? paso : 0.01;
  }

double LoteValido(double lote)
  {
   double paso   = PasoLote();
   double minimo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maximo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double l = MathFloor(lote / paso + 1e-9) * paso;
   if(l < minimo)
      l = minimo;
   if(maximo > 0 && l > maximo)
      l = maximo;
   int decimales = (int)MathMax(0, MathCeil(-MathLog10(paso)));
   return NormalizeDouble(l, decimales);
  }

// USD que gana o pierde 1 lote cuando el precio se mueve 1,00 (oro: 100 onzas = 100 USD).
double DolaresPorUnidadDePrecio()
  {
   double valor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tamano = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   return tamano > 0 ? valor / tamano : 0;
  }

bool EsMagiaPro(long m)
  {
   return m == MAGIA_PRO || m == MAGIA_PRO1 || m == MAGIA_PRO2 || m == MAGIA_PRO3;
  }

bool EsMagiaNuestra(long m)
  {
   return m == MAGIA_NOCHE || EsMagiaPro(m);
  }

// Cuenta las posiciones de una magia (o de todo Oro PRO si magia = MAGIA_PRO y todasLasPro = true).
int Contar(long magia, bool todasLasPro = false)
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      long m = PositionGetInteger(POSITION_MAGIC);
      if(m == magia || (todasLasPro && EsMagiaPro(m)))
         n++;
     }
   return n;
  }

// 1 comprado, -1 vendido, 0 por fuera (para las posiciones de Oro PRO).
int LadoPro()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || !EsMagiaPro(PositionGetInteger(POSITION_MAGIC)))
         continue;
      return PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
     }
   return 0;
  }

void Cerrar(bool soloNoche, bool soloPro, string motivo)
  {
   g_motivoCierre = motivo;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      long m = PositionGetInteger(POSITION_MAGIC);
      if(!((soloNoche && m == MAGIA_NOCHE) || (soloPro && EsMagiaPro(m))))
         continue;
      trade.SetExpertMagicNumber((ulong)m);
      if(trade.PositionClose(tk, (ulong)DeslizamientoPuntos))
         PrintFormat("OroBot: cerrada la posición %I64u (%s).", tk, motivo);
      else
         PrintFormat("OroBot: no se pudo cerrar %I64u (%s): %u %s", tk, motivo, trade.ResultRetcode(), trade.ResultRetcodeDescription());
     }
  }

string GV(string nombre)
  {
   return "OroBot_" + _Symbol + "_" + nombre;
  }

double LeerGV(string nombre, double porDefecto)
  {
   return GlobalVariableCheck(GV(nombre)) ? GlobalVariableGet(GV(nombre)) : porDefecto;
  }

//+------------------------------------------------------------------+
//| Los archivos                                                     |
//+------------------------------------------------------------------+
void Registrar(string archivo, string encabezado, string fila)
  {
   int h = FileOpen(CARPETA + "\\" + archivo, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ);
   if(h == INVALID_HANDLE)
     {
      PrintFormat("OroBot: no se pudo abrir %s (error %d).", archivo, GetLastError());
      return;
     }
   if(FileSize(h) == 0)
      FileWriteString(h, encabezado + "\r\n");
   FileSeek(h, 0, SEEK_END);
   FileWriteString(h, fila + "\r\n");
   FileClose(h);
  }

string N2(double x)
  {
   return DoubleToString(x, 2);
  }

// El precio de compra y venta cada 5 minutos, solo si el oro está cotizando.
void RegistrarSpread()
  {
   datetime ny = AhoraNY();
   if(MinutoNY(ny) % 5 != 0)
      return;
   datetime marca = (datetime)((long)ny - (long)ny % 60);
   if(marca == g_ultimoSpreadLog)
      return;
   long ultimaCotizacion = SymbolInfoInteger(_Symbol, SYMBOL_TIME);
   if((long)TimeTradeServer() - ultimaCotizacion > 120)
      return;
   g_ultimoSpreadLog = marca;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(bid <= 0 || ask <= 0)
      return;
   Registrar("spread.csv", "hora_ny;bid;ask;spread_usd", TextoNY(ny) + ";" + N2(bid) + ";" + N2(ask) + ";" + N2(ask - bid));
  }

//+------------------------------------------------------------------+
//| Riesgo                                                           |
//+------------------------------------------------------------------+
double ResultadoDelDia()
  {
   datetime ny = AhoraNY();
   MqlDateTime t;
   TimeToStruct(ny, t);
   long inicioNY = (long)ny - (t.hour * 3600 + t.min * 60 + t.sec) + 17 * 3600;
   if(inicioNY > (long)ny)
      inicioNY -= 86400;
   datetime inicioServidor = (datetime)(inicioNY + SegundosServidorSobreNY());
   double total = 0;
   if(HistorySelect(inicioServidor, (datetime)((long)TimeCurrent() + 60)))
     {
      for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
        {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0 || !EsMagiaNuestra(HistoryDealGetInteger(d, DEAL_MAGIC)) || HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol)
            continue;
         total += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_COMMISSION) + HistoryDealGetDouble(d, DEAL_SWAP);
        }
     }
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || !EsMagiaNuestra(PositionGetInteger(POSITION_MAGIC)))
         continue;
      total += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
     }
   return total;
  }

bool Bloqueado()
  {
   return PerdidaMaximaDiaUSD > 0 && (int)LeerGV("bloqueo", -1) == DiaDeTrading(AhoraNY());
  }

void RevisarPerdidaDelDia()
  {
   if(PerdidaMaximaDiaUSD <= 0 || Bloqueado())
      return;
   if((long)TimeTradeServer() - (long)g_ultimaRevisionPerdida < 5)
      return;
   g_ultimaRevisionPerdida = TimeTradeServer();
   double r = ResultadoDelDia();
   if(r > -PerdidaMaximaDiaUSD)
      return;
   GlobalVariableSet(GV("bloqueo"), DiaDeTrading(AhoraNY()));
   Cerrar(true, true, "pérdida máxima del día");
   Avisar(StringFormat("el día va en %.2f USD y el límite es %.2f: cerró lo suyo y no abre nada más hasta las 17:00 de Nueva York.", r, -PerdidaMaximaDiaUSD));
  }

bool PuedeAbrir()
  {
   if(!Activo || !g_puedeOperar)
      return false;
   if(!MQLInfoInteger(MQL_TESTER) && (!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED)))
      return false;
   return !Bloqueado();
  }

//+------------------------------------------------------------------+
//| Regla 1 · Noche                                                  |
//+------------------------------------------------------------------+
bool NocheDiaPermitido(int diaSemana)
  {
   switch(diaSemana)
     {
      case 0:
         return NocheDomingo;
      case 1:
         return NocheLunes;
      case 2:
         return NocheMartes;
      case 3:
         return NocheMiercoles;
      case 4:
         return NocheJueves;
     }
   return false;   // viernes y sábado: nunca, porque pasaría el fin de semana abierta
  }

void GestionarNoche()
  {
   datetime ny = AhoraNY();
   int minuto = MinutoNY(ny);
   int abiertas = Contar(MAGIA_NOCHE);
   // 1) La salida: desde las 3:00 hasta la hora de entrada, cierra lo que esté abierto.
   if(abiertas > 0 && minuto >= NocheHoraSalida * 60 && minuto < NocheHoraEntrada * 60)
     {
      if((long)TimeTradeServer() - (long)g_ultimoIntentoCierre >= 30)
        {
         g_ultimoIntentoCierre = TimeTradeServer();
         Cerrar(true, false, "salida de las " + IntegerToString(NocheHoraSalida) + ":00");
        }
      g_estado = "Noche: cerrando a la hora de salida";
      return;
     }
   if(abiertas > 0)
     {
      g_estado = "Noche: comprado hasta las " + IntegerToString(NocheHoraSalida) + ":00";
      return;
     }
   // 2) La entrada.
   int dia = DiaNY(ny);
   int desde = NocheHoraEntrada * 60;
   if(!NocheDiaPermitido(DiaSemanaNY(ny)))
     {
      g_estado = "Noche: hoy no entra (día)";
      return;
     }
   if((int)LeerGV("noche_dia", -1) == dia)
     {
      g_estado = "Noche: hoy ya entró";
      return;
     }
   if((int)LeerGV("noche_sin_spread", -1) == dia)
     {
      g_estado = "Noche: hoy no entró por el spread";
      return;
     }
   if(minuto < desde)
     {
      g_estado = StringFormat("Noche: espera las %d:00", NocheHoraEntrada);
      return;
     }
   if(minuto >= desde + NocheMinutosEspera)
     {
      if(minuto < desde + NocheMinutosEspera + 5)
        {
         GlobalVariableSet(GV("noche_sin_spread"), dia);
         Registrar("operaciones.csv", ENC_OPER, TextoNY(ny) + ";Noche;no entró;compra;" + N2(NocheLote) + ";;;;" + N2(SpreadUSD()) + ";;spread alto toda la espera;");
         Avisar(StringFormat("Noche: hoy no entró, el spread estuvo por encima de %.2f toda la espera (va en %.2f).", SpreadMaximoUSD, SpreadUSD()));
        }
      return;
     }
   if(!PuedeAbrir())
     {
      g_estado = "Noche: no puede abrir (" + (g_puedeOperar ? (Bloqueado() ? "pérdida máxima del día" : "inactivo o sin trading algorítmico") : g_motivoNoOpera) + ")";
      return;
     }
   double spread = SpreadUSD();
   if(spread > SpreadMaximoUSD)
     {
      g_estado = StringFormat("Noche: espera un spread de %.2f o menos (va en %.2f)", SpreadMaximoUSD, spread);
      return;
     }
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NocheStopUSD > 0 ? Precio(ask - NocheStopUSD) : 0;
   double lote = LoteValido(NocheLote);
   trade.SetExpertMagicNumber(MAGIA_NOCHE);
   if(trade.Buy(lote, _Symbol, 0, sl, 0, "Noche"))
     {
      GlobalVariableSet(GV("noche_dia"), dia);
      Avisar(StringFormat("Noche: compra de %.2f lote a %.2f (spread %.2f, stop %.2f). Vende a las %d:00 de Nueva York.", lote, ask, spread, sl, NocheHoraSalida));
     }
   else
      PrintFormat("OroBot: Noche, no se pudo comprar: %u %s", trade.ResultRetcode(), trade.ResultRetcodeDescription());
  }

//+------------------------------------------------------------------+
//| Indicadores, como los de TradingView y la réplica                |
//| (semilla = promedio simple de las primeras velas válidas)        |
//+------------------------------------------------------------------+
void Suavizar(const double &x[], int n, int largo, double alfa, double &salida[])
  {
   ArrayResize(salida, n);
   ArrayInitialize(salida, EMPTY_VALUE);
   double suma = 0, previo = EMPTY_VALUE;
   int cuenta = 0;
   for(int k = 0; k < n; k++)
     {
      if(x[k] == EMPTY_VALUE)
         continue;
      if(previo == EMPTY_VALUE)
        {
         suma += x[k];
         cuenta++;
         if(cuenta == largo)
           {
            previo = suma / largo;
            salida[k] = previo;
           }
        }
      else
        {
         previo = alfa * x[k] + (1.0 - alfa) * previo;
         salida[k] = previo;
        }
     }
  }

void Ema(const double &x[], int n, int largo, double &salida[])
  {
   Suavizar(x, n, largo, 2.0 / (largo + 1.0), salida);
  }

void Rma(const double &x[], int n, int largo, double &salida[])
  {
   Suavizar(x, n, largo, 1.0 / largo, salida);
  }

void RangoVerdadero(const double &h[], const double &l[], const double &c[], int n, double &tr[])
  {
   ArrayResize(tr, n);
   tr[0] = h[0] - l[0];
   for(int k = 1; k < n; k++)
      tr[k] = MathMax(h[k] - l[k], MathMax(MathAbs(h[k] - c[k - 1]), MathAbs(l[k] - c[k - 1])));
  }

void Atr(const double &h[], const double &l[], const double &c[], int n, int largo, double &salida[])
  {
   double tr[];
   RangoVerdadero(h, l, c, n, tr);
   Rma(tr, n, largo, salida);
  }

// ta.supertrend: dirección -1 = sube, 1 = baja.
void Supertrend(const double &h[], const double &l[], const double &c[], int n, double factor, int largo, double &linea[], int &dir[])
  {
   double a[];
   Atr(h, l, c, n, largo, a);
   ArrayResize(linea, n);
   ArrayResize(dir, n);
   double abajoPrev = 0, arribaPrev = 0, lineaPrev = EMPTY_VALUE;
   for(int k = 0; k < n; k++)
     {
      bool valido = (a[k] != EMPTY_VALUE);
      double medio = (h[k] + l[k]) / 2.0;
      double arriba = valido ? medio + factor * a[k] : EMPTY_VALUE;
      double abajo  = valido ? medio - factor * a[k] : EMPTY_VALUE;
      if(k > 0 && valido)
        {
         if(!(abajo > abajoPrev || c[k - 1] < abajoPrev))
            abajo = abajoPrev;
         if(!(arriba < arribaPrev || c[k - 1] > arribaPrev))
            arriba = arribaPrev;
        }
      int d;
      if(k == 0 || a[k - 1] == EMPTY_VALUE)
         d = 1;
      else
         if(lineaPrev == arribaPrev)
            d = (c[k] > arriba) ? -1 : 1;
         else
            d = (c[k] < abajo) ? 1 : -1;
      dir[k] = d;
      linea[k] = (d == -1) ? abajo : arriba;
      lineaPrev = linea[k];
      abajoPrev = valido ? abajo : 0;
      arribaPrev = valido ? arriba : 0;
     }
  }

void Rsi(const double &c[], int n, int largo, double &salida[])
  {
   double sube[], baja[];
   ArrayResize(sube, n);
   ArrayResize(baja, n);
   sube[0] = EMPTY_VALUE;
   baja[0] = EMPTY_VALUE;
   for(int k = 1; k < n; k++)
     {
      sube[k] = MathMax(c[k] - c[k - 1], 0.0);
      baja[k] = MathMax(c[k - 1] - c[k], 0.0);
     }
   double ms[], mb[];
   Rma(sube, n, largo, ms);
   Rma(baja, n, largo, mb);
   ArrayResize(salida, n);
   ArrayInitialize(salida, EMPTY_VALUE);
   for(int k = 0; k < n; k++)
     {
      if(ms[k] == EMPTY_VALUE || mb[k] == EMPTY_VALUE)
         continue;
      if(mb[k] == 0)
         salida[k] = 100.0;
      else
         if(ms[k] == 0)
            salida[k] = 0.0;
         else
            salida[k] = 100.0 - 100.0 / (1.0 + ms[k] / mb[k]);
     }
  }

// ta.dmi(14, 14)[2]
void Adx(const double &h[], const double &l[], const double &c[], int n, int largo, int suavizado, double &salida[])
  {
   double mas[], menos[], tr[];
   ArrayResize(mas, n);
   ArrayResize(menos, n);
   RangoVerdadero(h, l, c, n, tr);
   mas[0] = EMPTY_VALUE;
   menos[0] = EMPTY_VALUE;
   for(int k = 1; k < n; k++)
     {
      double up = h[k] - h[k - 1], down = l[k - 1] - l[k];
      mas[k] = (up > down && up > 0) ? up : 0.0;
      menos[k] = (down > up && down > 0) ? down : 0.0;
     }
   double str[], rm[], rn[];
   Rma(tr, n, largo, str);
   Rma(mas, n, largo, rm);
   Rma(menos, n, largo, rn);
   double dx[];
   ArrayResize(dx, n);
   ArrayInitialize(dx, EMPTY_VALUE);
   for(int k = 0; k < n; k++)
     {
      if(str[k] == EMPTY_VALUE || rm[k] == EMPTY_VALUE || rn[k] == EMPTY_VALUE || str[k] <= 0)
         continue;
      double p = 100.0 * rm[k] / str[k], m = 100.0 * rn[k] / str[k];
      dx[k] = MathAbs(p - m) / ((p + m) != 0 ? (p + m) : 1.0);
     }
   double ax[];
   Rma(dx, n, suavizado, ax);
   ArrayResize(salida, n);
   ArrayInitialize(salida, EMPTY_VALUE);
   for(int k = 0; k < n; k++)
      if(ax[k] != EMPTY_VALUE)
         salida[k] = 100.0 * ax[k];
  }

// La última vela CERRADA de la temporalidad mayor para la vela que empezó en tVela
// (lo mismo que close[1] con lookahead_on en TradingView: no repinta).
bool TemporalidadMayor(datetime tVela, double &cierre, double &media)
  {
   MqlRates g[];
   int n = CopyRates(_Symbol, ProHtf, 0, 400, g);
   if(n < ProHtfEma + 5)
      return false;
   int k = -1;
   for(int i = n - 1; i >= 0; i--)
      if(g[i].time <= tVela)
        {
         k = i;
         break;
        }
   if(k < 1)
      return false;
   double cc[];
   ArrayResize(cc, n);
   for(int i = 0; i < n; i++)
      cc[i] = g[i].close;
   double e[];
   Ema(cc, n, ProHtfEma, e);
   if(e[k - 1] == EMPTY_VALUE)
      return false;
   cierre = cc[k - 1];
   media = e[k - 1];
   return true;
  }

//+------------------------------------------------------------------+
//| Regla 2 · Oro PRO                                                |
//+------------------------------------------------------------------+
void Abrir(int lado, double lote, double sl, double tp, long magia, string nota)
  {
   if(lote <= 0)
      return;
   trade.SetExpertMagicNumber((ulong)magia);
   bool ok = (lado == 1) ? trade.Buy(lote, _Symbol, 0, sl, tp, nota) : trade.Sell(lote, _Symbol, 0, sl, tp, nota);
   if(!ok)
      PrintFormat("OroBot: Oro PRO, no se pudo abrir %s: %u %s", nota, trade.ResultRetcode(), trade.ResultRetcodeDescription());
  }

void AbrirPro(int lado, double distancia)
  {
   double precio = (lado == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl  = Precio(precio - lado * distancia);
   double tp1 = Precio(precio + lado * ProR1 * distancia);
   double tp2 = Precio(precio + lado * ProR2 * distancia);
   double tp3 = Precio(precio + lado * ProR3 * distancia);
   double lote = ProLoteFijo;
   if(ProTipoLote == LOTE_RIESGO)
     {
      double usd = AccountInfoDouble(ACCOUNT_EQUITY) * ProRiesgoPct / 100.0;
      double porLote = distancia * DolaresPorUnidadDePrecio();
      lote = porLote > 0 ? usd / porLote : 0;
     }
   lote = LoteValido(lote);
   double paso = PasoLote();
   int unidades = (int)MathRound(lote / paso);
   bool cobertura = (AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING);
   GlobalVariableSet(GV("pro_entrada"), precio);
   GlobalVariableSet(GV("pro_tp1"), tp1);
   if(cobertura && unidades >= 3)
     {
      double p1 = MathMin(ProParte1Pct, 100.0);
      int u1 = (int)MathRound(unidades * p1 / 100.0);
      int u2 = (int)MathRound(unidades * MathMin(ProParte2Pct, 100.0 - p1) / 100.0);
      u2 = (int)MathMin(u2, unidades - u1);
      int u3 = unidades - u1 - u2;
      Abrir(lado, LoteValido(u1 * paso), sl, tp1, MAGIA_PRO1, "Oro PRO TP1");
      Abrir(lado, LoteValido(u2 * paso), sl, tp2, MAGIA_PRO2, "Oro PRO TP2");
      if(u3 > 0)
         Abrir(lado, LoteValido(u3 * paso), sl, tp3, MAGIA_PRO3, "Oro PRO TP3");
     }
   else
     {
      double tp = (ProUnSoloObjetivo == TP_UNICO_1) ? tp1 : ((ProUnSoloObjetivo == TP_UNICO_3) ? tp3 : tp2);
      Abrir(lado, lote, sl, tp, MAGIA_PRO, "Oro PRO");
     }
   Avisar(StringFormat("Oro PRO: %s de %.2f lote a %.2f · SL %.2f · TP1 %.2f · TP2 %.2f · TP3 %.2f.",
                       lado == 1 ? "compra" : "venta", lote, precio, sl, tp1, tp2, tp3));
  }

// Mueve el stop según los objetivos que ya salieron: a la entrada después del TP1 y al TP1 después del TP2.
void AjustarStopsPro()
  {
   if(Contar(MAGIA_PRO, true) == 0)
      return;
   double entrada = LeerGV("pro_entrada", 0), tp1 = LeerGV("pro_tp1", 0);
   if(entrada <= 0 || tp1 <= 0)
      return;
   int lado = LadoPro();
   bool unica = Contar(MAGIA_PRO) > 0;
   bool hay1 = Contar(MAGIA_PRO1) > 0, hay2 = Contar(MAGIA_PRO2) > 0, hay3 = Contar(MAGIA_PRO3) > 0;
   double nuevo = 0;
   if(unica)
     {
      double ahora = (lado == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      if(ProMoverAEntrada && ((lado == 1 && ahora >= tp1) || (lado == -1 && ahora <= tp1)))
         nuevo = entrada;
     }
   else
      if(!hay1 && (hay2 || hay3))
        {
         if(!hay2 && hay3 && ProMoverATp1)
            nuevo = tp1;
         else
            if(ProMoverAEntrada)
               nuevo = entrada;
        }
   if(nuevo <= 0)
      return;
   nuevo = Precio(nuevo);
   double punto = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || !EsMagiaPro(PositionGetInteger(POSITION_MAGIC)))
         continue;
      double slActual = PositionGetDouble(POSITION_SL);
      bool mejora = (lado == 1) ? (slActual < nuevo - punto / 2) : (slActual == 0 || slActual > nuevo + punto / 2);
      if(!mejora)
         continue;
      trade.SetExpertMagicNumber((ulong)PositionGetInteger(POSITION_MAGIC));
      if(!trade.PositionModify(tk, nuevo, PositionGetDouble(POSITION_TP)))
         PrintFormat("OroBot: no se pudo mover el stop de %I64u a %.2f: %u", tk, nuevo, trade.ResultRetcode());
     }
  }

void EvaluarVelaPro()
  {
   MqlRates r[];
   int n = CopyRates(_Symbol, ProVelas, 1, BARRAS, r);   // velas cerradas, de la más vieja a la más nueva
   int minimo = (int)MathMax(ProEmaLargo, MathMax(ProStAtr, ProAtrLargo)) + 50;
   if(n < minimo)
      return;
   double h[], l[], c[];
   ArrayResize(h, n);
   ArrayResize(l, n);
   ArrayResize(c, n);
   for(int i = 0; i < n; i++)
     {
      h[i] = r[i].high;
      l[i] = r[i].low;
      c[i] = r[i].close;
     }
   double linea[];
   int dir[];
   Supertrend(h, l, c, n, ProStFactor, ProStAtr, linea, dir);
   double ema[], atr[], rsi[], adx[];
   Ema(c, n, ProEmaLargo, ema);
   Atr(h, l, c, n, ProAtrLargo, atr);
   Rsi(c, n, 14, rsi);
   if(ProUsarAdx)
      Adx(h, l, c, n, 14, 14, adx);
   int k = n - 1;   // la vela que acaba de cerrar
   int offs = SegundosServidorSobreNY();
   datetime nyVela = (datetime)((long)r[k].time - offs);
   int minVela = MinutoNY(nyVela), minAnt = MinutoNY((datetime)((long)r[k - 1].time - offs));
   bool enHorario = (minVela >= ProHoraDesde * 60 && minVela < ProHoraHasta * 60);
   bool enHorarioAnt = (minAnt >= ProHoraDesde * 60 && minAnt < ProHoraHasta * 60);
   // 1) Fin del horario: cierra al cierre de la primera vela fuera de él.
   if(enHorarioAnt && !enHorario && Contar(MAGIA_PRO, true) > 0)
     {
      Cerrar(false, true, "fin del horario");
      return;
     }
   bool giroArriba = (dir[k] < 0 && dir[k - 1] > 0);
   bool giroAbajo = (dir[k] > 0 && dir[k - 1] < 0);
   if(!enHorario || (!giroArriba && !giroAbajo))
      return;
   if(ema[k] == EMPTY_VALUE || atr[k] == EMPTY_VALUE || rsi[k] == EMPTY_VALUE || (ProUsarAdx && adx[k] == EMPTY_VALUE))
      return;
   // 2) Los filtros, en el minuto de la vuelta.
   double htfCierre = 0, htfMedia = 0;
   bool htfOk = !ProUsarHtf || TemporalidadMayor(r[k].time, htfCierre, htfMedia);
   string frenos = "";
   if(giroArriba)
     {
      if(ProUsarEma && !(c[k] > ema[k]))
         frenos += "precio bajo la EMA; ";
      if(ProUsarHtf && !(htfOk && htfCierre > htfMedia))
         frenos += "temporalidad mayor a la baja; ";
      if(ProUsarRsi && !(rsi[k] < 70))
         frenos += "RSI 70 o más; ";
     }
   else
     {
      if(ProUsarEma && !(c[k] < ema[k]))
         frenos += "precio sobre la EMA; ";
      if(ProUsarHtf && !(htfOk && htfCierre < htfMedia))
         frenos += "temporalidad mayor al alza; ";
      if(ProUsarRsi && !(rsi[k] > 30))
         frenos += "RSI 30 o menos; ";
     }
   if(ProUsarAdx && !(adx[k] >= ProAdxMinimo))
      frenos += "ADX bajo el mínimo; ";
   int lado = (frenos == "") ? (giroArriba ? 1 : -1) : 0;
   Registrar("senales.csv", "hora_ny;vuelta;cierre;ema;htf_cierre;htf_ema;rsi;adx;entra;frenos",
             TextoNY(nyVela) + ";" + (giroArriba ? "arriba" : "abajo") + ";" + N2(c[k]) + ";" + N2(ema[k]) + ";" + N2(htfCierre) + ";" + N2(htfMedia) + ";" +
             DoubleToString(rsi[k], 1) + ";" + (ProUsarAdx ? DoubleToString(adx[k], 1) : "") + ";" + (lado != 0 ? "sí" : "no") + ";" + frenos);
   if(lado == 0)
      return;
   // 3) La entrada, o la vuelta con la señal contraria.
   int ladoActual = LadoPro();
   if(ladoActual == lado)
      return;
   if(ladoActual != 0)
     {
      if(!ProSenalContraria)
         return;
      Cerrar(false, true, "señal contraria");
     }
   if(!PuedeAbrir())
      return;
   double spread = SpreadUSD();
   if(spread > SpreadMaximoUSD)
     {
      PrintFormat("OroBot: Oro PRO no entra: el spread va en %.2f y el máximo es %.2f.", spread, SpreadMaximoUSD);
      return;
     }
   double distancia = MathMax(ProAtrMult * atr[k], ProStopMinAtr * atr[k]);
   if(distancia <= 0)
      return;
   AbrirPro(lado, distancia);
  }

void GestionarPro()
  {
   AjustarStopsPro();
   datetime t0 = iTime(_Symbol, ProVelas, 0);
   if(t0 == 0 || t0 == g_ultimaVelaPro)
      return;
   g_ultimaVelaPro = t0;
   EvaluarVelaPro();
  }

//+------------------------------------------------------------------+
//| El panel                                                         |
//+------------------------------------------------------------------+
void Panel()
  {
   bool demo = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);
   string regla = (Regla == REGLA_NOCHE) ? "Noche (19:00 a 3:00)" : ((Regla == REGLA_ORO_PRO) ? "Oro PRO (Supertrend, 8:00 a 12:00)" : "Las dos");
   string texto = "ORO BOT · cuenta " + (demo ? "DEMO" : "REAL") + " · " + _Symbol + "\n";
   texto += "Regla: " + regla + " · " + (Activo ? "activo" : "INACTIVO") + "\n";
   texto += "Hora de Nueva York: " + TextoNY(AhoraNY()) + StringFormat(" (servidor %+d h)", SegundosServidorSobreNY() / 3600) + "\n";
   texto += StringFormat("Spread: %.2f USD (máximo para entrar %.2f)\n", SpreadUSD(), SpreadMaximoUSD);
   texto += StringFormat("Posiciones: Noche %d · Oro PRO %d\n", Contar(MAGIA_NOCHE), Contar(MAGIA_PRO, true));
   texto += StringFormat("Resultado del día de trading: %.2f USD (límite %.2f)%s\n", ResultadoDelDia(), -PerdidaMaximaDiaUSD, Bloqueado() ? " · BLOQUEADO" : "");
   if(!g_puedeOperar)
      texto += "NO OPERA: " + g_motivoNoOpera + "\n";
   texto += g_estado + "\n";
   texto += "No predice el precio: ejecuta una regla. Archivos en MQL5\\Files\\OroBot.";
   Comment(texto);
  }

//+------------------------------------------------------------------+
//| Eventos                                                          |
//+------------------------------------------------------------------+
int OnInit()
  {
   trade.SetDeviationInPoints((ulong)DeslizamientoPuntos);
   trade.SetTypeFillingBySymbol(_Symbol);
   FolderCreate(CARPETA);
   bool demo = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);
   bool oro = (StringFind(_Symbol, "XAU") >= 0 || StringFind(_Symbol, "GOLD") >= 0);
   g_puedeOperar = true;
   g_motivoNoOpera = "";
   if(!demo && !PermitirCuentaReal)
     {
      g_puedeOperar = false;
      g_motivoNoOpera = "la cuenta es REAL y no está autorizada (Permitir cuenta real = falso)";
      Alert("OroBot: ", g_motivoNoOpera);
     }
   if(!oro)
     {
      g_puedeOperar = false;
      g_motivoNoOpera = "el gráfico no es de oro (" + _Symbol + ")";
     }
   PrintFormat("OroBot listo. Servidor %s · GMT %s · Nueva York %s (servidor %+d h sobre Nueva York) · cuenta %s · %s.",
               TimeToString(TimeTradeServer(), TIME_DATE | TIME_MINUTES), TimeToString(TimeGMT(), TIME_DATE | TIME_MINUTES),
               TextoNY(AhoraNY()), SegundosServidorSobreNY() / 3600, demo ? "DEMO" : "REAL",
               (AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING) ? "cobertura (varias posiciones)" : "neteo (una posición)");
   EventSetTimer(1);
   Panel();
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Comment("");
  }

void OnTick()
  {
   if(Regla == REGLA_ORO_PRO || Regla == REGLA_LAS_DOS)
      GestionarPro();
  }

void OnTimer()
  {
   if(!g_avisoInicial)
     {
      // El primer aviso sirve para comprobar que los avisos al celular llegan.
      g_avisoInicial = true;
      bool demo = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);
      string regla = (Regla == REGLA_NOCHE) ? "Noche" : ((Regla == REGLA_ORO_PRO) ? "Oro PRO" : "las dos reglas");
      Avisar("listo en la cuenta " + (demo ? "DEMO" : "REAL") + " con " + regla + (g_puedeOperar ? "." : ". NO OPERA: " + g_motivoNoOpera + "."));
     }
   RegistrarSpread();
   RevisarPerdidaDelDia();
   if(Regla == REGLA_NOCHE || Regla == REGLA_LAS_DOS)
      GestionarNoche();
   if((Regla == REGLA_ORO_PRO || Regla == REGLA_LAS_DOS) && g_estado == "")
      g_estado = "Oro PRO: espera una vuelta del Supertrend en el horario";
   Panel();
  }

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
  {
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(trans.deal))
      return;
   long magia = HistoryDealGetInteger(trans.deal, DEAL_MAGIC);
   if(!EsMagiaNuestra(magia) || HistoryDealGetString(trans.deal, DEAL_SYMBOL) != _Symbol)
      return;
   long entrada = HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
   long tipo = HistoryDealGetInteger(trans.deal, DEAL_TYPE);
   long razon = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   string queEs = (entrada == DEAL_ENTRY_IN) ? "entrada" : ((entrada == DEAL_ENTRY_OUT) ? "salida" : "otra");
   string lado = (tipo == DEAL_TYPE_BUY) ? "compra" : "venta";
   string motivo;
   if(razon == DEAL_REASON_SL)
      motivo = "stop";
   else
      if(razon == DEAL_REASON_TP)
         motivo = "objetivo";
      else
         if(razon == DEAL_REASON_SO)
            motivo = "stop out";
         else
            if(razon == DEAL_REASON_EXPERT)
               motivo = (entrada == DEAL_ENTRY_IN) ? "señal" : g_motivoCierre;
            else
               motivo = "a mano";
   double resultado = HistoryDealGetDouble(trans.deal, DEAL_PROFIT) + HistoryDealGetDouble(trans.deal, DEAL_COMMISSION) + HistoryDealGetDouble(trans.deal, DEAL_SWAP);
   string regla = (magia == MAGIA_NOCHE) ? "Noche" : "Oro PRO";
   double sl = 0, tp = 0;
   if(PositionSelectByTicket(trans.position))
     {
      sl = PositionGetDouble(POSITION_SL);
      tp = PositionGetDouble(POSITION_TP);
     }
   Registrar("operaciones.csv", ENC_OPER,
             TextoNY(AhoraNY()) + ";" + regla + ";" + queEs + ";" + lado + ";" + N2(HistoryDealGetDouble(trans.deal, DEAL_VOLUME)) + ";" +
             N2(HistoryDealGetDouble(trans.deal, DEAL_PRICE)) + ";" + N2(sl) + ";" + N2(tp) + ";" + N2(SpreadUSD()) + ";" +
             (entrada == DEAL_ENTRY_IN ? "" : N2(resultado)) + ";" + motivo + ";" + IntegerToString((long)trans.position));
   if(entrada == DEAL_ENTRY_OUT)
      Avisar(StringFormat("%s: salió %.2f lote en %s a %.2f · resultado %.2f USD.", regla, HistoryDealGetDouble(trans.deal, DEAL_VOLUME), motivo,
                          HistoryDealGetDouble(trans.deal, DEAL_PRICE), resultado));
  }
//+------------------------------------------------------------------+
