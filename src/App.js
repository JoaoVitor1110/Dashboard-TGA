import { useState, useEffect, useMemo, useCallback } from "react";
import Papa from "papaparse";

// ══════════════════════════════════════════════════════════════════════════════
// CONFIGURAÇÃO — altere CSV_URL para a URL pública do CSV no SharePoint/GitHub
// ══════════════════════════════════════════════════════════════════════════════
const CSV_URL = "./backlog.csv";
// Exemplo SharePoint: "https://tgaempregos.sharepoint.com/.../backlog.csv?download=1"
// Exemplo GitHub raw: "https://raw.githubusercontent.com/JoaoVitor1110/Dashboard-TGA/main/public/backlog.csv"

const PRIO_COLOR = { URGENTE:"#ef4444", ALTA:"#f97316", MEDIA:"#eab308", BAIXA:"#6b7280" };
const PRIO_BG    = { URGENTE:"#1c0a0a", ALTA:"#1c0f0a", MEDIA:"#1c1a0a", BAIXA:"#111827" };
const MEDALHAS   = ["🥇","🥈","🥉"];

const isAtivo    = v => !["FECHADA","CANCELADA"].includes((v.STATUS||"").toUpperCase());
const isAprovado = v => {
  const o = (v["ULTIMA MOVIMENTAÇÃO2"]||"").toUpperCase();
  const s = (v.STATUS||"").toUpperCase();
  return o.includes("APROVAD") || s === "ADMISSIONAL" || s === "FECHADA";
};

function excelDate(val) {
  try {
    const v = parseFloat(val);
    if (v > 40000) {
      const d = new Date(Date.UTC(1899,11,30) + v * 86400000);
      return d.toISOString().slice(0,10);
    }
  } catch(e) {}
  return String(val||"").slice(0,10);
}

export default function App() {
  const [data,       setData]       = useState([]);
  const [slide,      setSlide]      = useState(0);
  const [clock,      setClock]      = useState(new Date());
  const [loading,    setLoading]    = useState(true);
  const [lastUpdate, setLastUpdate] = useState(null);

  // Relógio ao vivo
  useEffect(() => {
    const t = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  // Auto-rotate slides a cada 12s
  useEffect(() => {
    const t = setInterval(() => setSlide(s => (s + 1) % 3), 12000);
    return () => clearInterval(t);
  }, []);

  // Carrega e parseia CSV
  const loadCSV = useCallback(() => {
    Papa.parse(`${CSV_URL}?t=${Date.now()}`, {
      download: true,
      header: true,
      delimiter: ";",
      skipEmptyLines: true,
      complete: ({ data: rows }) => {
        const parsed = rows.map(r => ({
          ...r,
          "DIAS EM ABERTO": parseFloat(r["DIAS EM ABERTO"]) || 0,
          QTD:    parseInt(r.QTD) || 1,
          STATUS:     (r.STATUS||"").trim().toUpperCase(),
          PRIORIDADE: (r.PRIORIDADE||"").trim().toUpperCase(),
          RECRUTADOR: (r.RECRUTADOR||"").trim(),
          CLIENTE:    (r.CLIENTE||"").trim(),
          VAGA:       (r.VAGA||"").trim(),
          "ULTIMA MOVIMENTAÇÃO": excelDate(r["ULTIMA MOVIMENTAÇÃO"]),
        }));
        setData(parsed);
        setLastUpdate(new Date());
        setLoading(false);
      },
      error: () => setLoading(false),
    });
  }, []);

  // Carrega ao iniciar + a cada 5 minutos
  useEffect(() => {
    loadCSV();
    const t = setInterval(loadCSV, 300000);
    return () => clearInterval(t);
  }, [loadCSV]);

  // Dados derivados
  const ativos   = useMemo(() => data.filter(isAtivo), [data]);
  const fechadas = useMemo(() => data.filter(v => v.STATUS === "FECHADA"), [data]);
  const urgentes = useMemo(() => ativos.filter(v => v.PRIORIDADE === "URGENTE").sort((a,b) => b["DIAS EM ABERTO"] - a["DIAS EM ABERTO"]), [ativos]);
  const alta     = useMemo(() => ativos.filter(v => v.PRIORIDADE === "ALTA").sort((a,b) => b["DIAS EM ABERTO"] - a["DIAS EM ABERTO"]), [ativos]);

  // Stats por recrutadora
  const recStats = useMemo(() => {
    const m = {};
    data.forEach(v => {
      const r = v.RECRUTADOR || "—";
      if (!m[r]) m[r] = { enviadas:0, aprovados:0, fechadas:0, total:0 };
      m[r].total++;
      if ((v["ULTIMA MOVIMENTAÇÃO2"]||"").toUpperCase().includes("ENVIAD")) m[r].enviadas++;
      if (isAprovado(v)) m[r].aprovados++;
      if (v.STATUS === "FECHADA") m[r].fechadas++;
    });
    return Object.entries(m)
      .map(([r,v]) => ({r,...v}))
      .filter(x => x.r !== "—")
      .sort((a,b) => b.aprovados - a.aprovados);
  }, [data]);

  // Fechadas agrupadas por data
  const fechadasDia = useMemo(() => {
    const m = {};
    fechadas.forEach(v => {
      const d = v["ULTIMA MOVIMENTAÇÃO"]?.slice(0,10) || "?";
      m[d] = (m[d]||0) + 1;
    });
    return Object.entries(m).sort((a,b) => b[0].localeCompare(a[0])).slice(0,8);
  }, [fechadas]);

  const maxFech  = Math.max(...fechadasDia.map(x=>x[1]), 1);
  const maxAprov = Math.max(...recStats.map(r=>r.aprovados), 1);
  const maxEnv   = Math.max(...recStats.map(r=>r.enviadas), 1);
  const maxFechR = Math.max(...recStats.map(r=>r.fechadas), 1);

  const hora  = clock.toLocaleTimeString("pt-BR", {hour:"2-digit",minute:"2-digit",second:"2-digit"});
  const dataF = clock.toLocaleDateString("pt-BR", {weekday:"short",day:"2-digit",month:"short"});

  if (loading) return (
    <div style={{display:"flex",alignItems:"center",justifyContent:"center",height:"100vh",background:"#0a0f1e",flexDirection:"column",gap:"1rem"}}>
      <div style={{fontSize:"3rem"}}>⏳</div>
      <div style={{fontSize:"1.2rem",color:"#64748b"}}>Carregando dados...</div>
    </div>
  );

  // ── Sub-componentes ────────────────────────────────────────────────────────
  const VagaRow = ({v, cor}) => {
    const dias = v["DIAS EM ABERTO"];
    const dc   = dias>=60?"#ef4444":dias>=30?"#fb923c":"#4ade80";
    return (
      <div style={{display:"flex",alignItems:"center",gap:"0.8vw",padding:"0.55vw 1.2vw",borderBottom:"1px solid #0f172a",background:"#0d1424"}}>
        <div style={{width:3,alignSelf:"stretch",background:cor,borderRadius:2,flexShrink:0}}/>
        <div style={{flex:1,minWidth:0}}>
          <div style={{fontSize:"0.95vw",fontWeight:700,color:"#f1f5f9",whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis"}}>{v.VAGA}</div>
          <div style={{fontSize:"0.7vw",color:"#64748b",marginTop:"0.1vw",whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis"}}>{v.CLIENTE}</div>
        </div>
        <div style={{display:"flex",gap:"0.6vw",alignItems:"center",flexShrink:0}}>
          {v.RECRUTADOR
            ? <span style={{fontSize:"0.68vw",color:"#94a3b8",background:"#1e293b",padding:"2px 8px",borderRadius:12,whiteSpace:"nowrap"}}>👤 {v.RECRUTADOR}</span>
            : <span style={{fontSize:"0.68vw",color:"#f87171",background:"#2d1010",padding:"2px 8px",borderRadius:12,whiteSpace:"nowrap"}}>⚠ SEM REC.</span>
          }
          <span style={{fontSize:"1.2vw",fontWeight:900,color:dc,minWidth:"3.5vw",textAlign:"right"}}>{dias}d</span>
        </div>
      </div>
    );
  };

  const BarRow = ({label, value, max, color}) => (
    <div style={{display:"flex",alignItems:"center",gap:"0.8vw",marginBottom:"0.6vw"}}>
      <div style={{width:"5.5vw",fontSize:"0.8vw",fontWeight:600,color:"#94a3b8",flexShrink:0,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap"}}>{label}</div>
      <div style={{flex:1,height:"1vw",background:"#1e293b",borderRadius:4,overflow:"hidden"}}>
        <div style={{width:`${max>0?(value/max)*100:0}%`,height:"100%",background:color,borderRadius:4}}/>
      </div>
      <div style={{fontSize:"1.1vw",fontWeight:900,color,minWidth:"2.5vw",textAlign:"right"}}>{value}</div>
    </div>
  );

  const Slide1 = () => (
    <div style={{flex:1,display:"grid",gridTemplateColumns:"1fr 1fr",overflow:"hidden"}}>
      {[{list:urgentes,prio:"URGENTE",symbol:"⚠"},{list:alta,prio:"ALTA",symbol:"▲ ALTA PRIORIDADE"}].map(({list,prio,symbol}) => (
        <div key={prio} style={{borderRight:prio==="URGENTE"?"1px solid #0f172a":"none",display:"flex",flexDirection:"column",overflow:"hidden"}}>
          <div style={{padding:"0.6vw 1.4vw",background:PRIO_BG[prio],display:"flex",alignItems:"center",gap:"0.8vw",flexShrink:0}}>
            <span style={{fontSize:"1vw",fontWeight:800,color:PRIO_COLOR[prio],letterSpacing:".06em"}}>{symbol}</span>
            <span style={{fontSize:"0.72vw",background:PRIO_COLOR[prio],color:"#fff",padding:"2px 10px",borderRadius:20,fontWeight:700}}>{list.length} vagas</span>
          </div>
          <div style={{flex:1,overflowY:"hidden",display:"flex",flexDirection:"column"}}>
            {list.slice(0,10).map((v,i) => <VagaRow key={i} v={v} cor={PRIO_COLOR[prio]}/>)}
            {list.length>10 && <div style={{fontSize:"0.7vw",color:"#475569",padding:"0.4vw 1.4vw"}}>+{list.length-10} vagas</div>}
          </div>
        </div>
      ))}
    </div>
  );

  const Slide2 = () => (
    <div style={{flex:1,display:"grid",gridTemplateColumns:"1.3fr 1fr",overflow:"hidden"}}>
      <div style={{borderRight:"1px solid #0f172a",padding:"1.2vw 2vw",display:"flex",flexDirection:"column",overflow:"hidden"}}>
        <div style={{fontSize:"1vw",fontWeight:800,color:"#4ade80",marginBottom:"1vw",letterSpacing:".06em"}}>✅ FECHADAS POR DATA</div>
        <div style={{flex:1,display:"flex",flexDirection:"column",justifyContent:"space-around"}}>
          {fechadasDia.map(([d,n]) => (
            <div key={d} style={{display:"flex",alignItems:"center",gap:"1vw"}}>
              <div style={{width:"5vw",fontSize:"0.8vw",color:"#64748b",textAlign:"right",flexShrink:0}}>{d.slice(5)}</div>
              <div style={{flex:1,height:"1.4vw",background:"#1e293b",borderRadius:4,overflow:"hidden"}}>
                <div style={{width:`${(n/maxFech)*100}%`,height:"100%",background:"linear-gradient(90deg,#16a34a,#4ade80)",borderRadius:4}}/>
              </div>
              <div style={{width:"2.5vw",fontSize:"1.4vw",fontWeight:900,color:"#4ade80",textAlign:"right",flexShrink:0}}>{n}</div>
            </div>
          ))}
        </div>
        <div style={{marginTop:"1vw",padding:"0.8vw 1.4vw",background:"#052e16",borderRadius:8,display:"flex",justifyContent:"space-between",alignItems:"center"}}>
          <span style={{fontSize:"0.8vw",color:"#86efac",fontWeight:600,letterSpacing:".04em"}}>TOTAL VAGAS FECHADAS</span>
          <span style={{fontSize:"2.8vw",fontWeight:900,color:"#4ade80"}}>{fechadas.length}</span>
        </div>
      </div>
      <div style={{padding:"1.2vw 1.5vw",display:"flex",flexDirection:"column",overflow:"hidden"}}>
        <div style={{fontSize:"1vw",fontWeight:800,color:"#94a3b8",marginBottom:"0.8vw",letterSpacing:".06em"}}>ÚLTIMAS FECHADAS</div>
        <div style={{flex:1,overflowY:"hidden",display:"flex",flexDirection:"column",gap:"0.4vw"}}>
          {fechadas.slice(0,11).map((v,i) => (
            <div key={i} style={{padding:"0.5vw 0.8vw",background:"#052e16",borderRadius:6,display:"flex",alignItems:"center",gap:"0.6vw"}}>
              <div style={{width:3,background:"#4ade80",borderRadius:2,alignSelf:"stretch",flexShrink:0}}/>
              <div style={{flex:1,minWidth:0}}>
                <div style={{fontSize:"0.82vw",fontWeight:600,whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis"}}>{v.VAGA}</div>
                <div style={{fontSize:"0.66vw",color:"#86efac"}}>{v.CLIENTE} · {v.RECRUTADOR||"—"}</div>
              </div>
              <div style={{fontSize:"0.68vw",color:"#4ade80",fontWeight:700,flexShrink:0}}>{v["ULTIMA MOVIMENTAÇÃO"]?.slice(5)||"—"}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const Slide3 = () => (
    <div style={{flex:1,display:"grid",gridTemplateColumns:"1fr 1fr",overflow:"hidden"}}>
      <div style={{borderRight:"1px solid #0f172a",padding:"1.2vw 2vw",display:"flex",flexDirection:"column",overflow:"hidden"}}>
        <div style={{fontSize:"1vw",fontWeight:800,color:"#fbbf24",marginBottom:"1vw",letterSpacing:".06em"}}>🏆 CANDIDATOS APROVADOS</div>
        <div style={{flex:1,display:"flex",flexDirection:"column",justifyContent:"space-around"}}>
          {recStats.map(({r,aprovados},i) => {
            const cor = i===0?"#fbbf24":i===1?"#d1d5db":i===2?"#fb923c":"#60a5fa";
            const bg  = i===0?"linear-gradient(90deg,#b45309,#fbbf24)":i===1?"linear-gradient(90deg,#374151,#9ca3af)":i===2?"linear-gradient(90deg,#7c2d12,#fb923c)":"linear-gradient(90deg,#1e3a5f,#60a5fa)";
            return (
              <div key={r} style={{display:"flex",alignItems:"center",gap:"0.8vw"}}>
                <div style={{width:"1.5vw",fontSize:"1vw",textAlign:"center",flexShrink:0}}>{MEDALHAS[i]||""}</div>
                <div style={{width:"5.5vw",fontSize:"1vw",fontWeight:700,color:"#f1f5f9",flexShrink:0,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap"}}>{r}</div>
                <div style={{flex:1,height:"2vw",background:"#1e293b",borderRadius:6,overflow:"hidden"}}>
                  <div style={{width:`${(aprovados/maxAprov)*100}%`,height:"100%",background:bg,borderRadius:6}}/>
                </div>
                <div style={{fontSize:"2.2vw",fontWeight:900,color:cor,minWidth:"4vw",textAlign:"right",lineHeight:1}}>{aprovados}</div>
              </div>
            );
          })}
        </div>
        <div style={{marginTop:"0.8vw",padding:"0.7vw 1.2vw",background:"#1c1005",borderRadius:8,display:"flex",justifyContent:"space-between",alignItems:"center",border:"1px solid #78350f"}}>
          <span style={{fontSize:"0.75vw",color:"#fde68a",fontWeight:600,letterSpacing:".04em"}}>TOTAL APROVADOS</span>
          <span style={{fontSize:"2.2vw",fontWeight:900,color:"#fbbf24"}}>{recStats.reduce((a,r)=>a+r.aprovados,0)}</span>
        </div>
      </div>
      <div style={{padding:"1.2vw 2vw",display:"flex",flexDirection:"column",overflow:"hidden",gap:"0.8vw"}}>
        <div style={{flex:1,display:"flex",flexDirection:"column",overflow:"hidden"}}>
          <div style={{fontSize:"0.85vw",fontWeight:700,color:"#60a5fa",marginBottom:"0.8vw",letterSpacing:".06em"}}>📨 ENCAMINHADOS</div>
          <div style={{flex:1,display:"flex",flexDirection:"column",justifyContent:"space-around"}}>
            {recStats.map(({r,enviadas}) => <BarRow key={r} label={r} value={enviadas} max={maxEnv} color="#3b82f6"/>)}
          </div>
        </div>
        <div style={{height:1,background:"#1e293b",flexShrink:0}}/>
        <div style={{flex:1,display:"flex",flexDirection:"column",overflow:"hidden"}}>
          <div style={{fontSize:"0.85vw",fontWeight:700,color:"#4ade80",marginBottom:"0.8vw",letterSpacing:".06em"}}>✅ VAGAS FECHADAS</div>
          <div style={{flex:1,display:"flex",flexDirection:"column",justifyContent:"space-around"}}>
            {recStats.map(({r,fechadas:f}) => <BarRow key={r} label={r} value={f} max={maxFechR} color="#22c55e"/>)}
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div style={{width:"100vw",height:"100vh",background:"#0a0f1e",display:"flex",flexDirection:"column",overflow:"hidden"}}>
      {/* TOP BAR */}
      <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",background:"#111827",padding:"0 2vw",height:"10%",flexShrink:0,borderBottom:"2px solid #1d4ed8"}}>
        <div style={{display:"flex",alignItems:"center",gap:"1.2vw",flexShrink:0}}>
          <img src="./logo.png" alt="TGA" style={{height:"6vw",maxHeight:64,minHeight:36,objectFit:"contain"}}/>
          <div style={{width:1,height:"4vw",background:"#1d4ed8",flexShrink:0}}/>
          <span style={{fontSize:"0.8vw",color:"#64748b",letterSpacing:".04em"}}>PAINEL OPERACIONAL · BACKLOG DE VAGAS</span>
        </div>
        <div style={{display:"flex",gap:"2vw",alignItems:"center"}}>
          {[{label:"VAGAS ATIVAS",value:ativos.length,color:"#60a5fa"},{label:"URGENTES",value:urgentes.length,color:"#f87171"},{label:"FECHADAS",value:fechadas.length,color:"#4ade80"}].map(k => (
            <div key={k.label} style={{textAlign:"center",padding:"0 1.2vw",borderLeft:"1px solid #1e293b"}}>
              <div style={{fontSize:"2.4vw",fontWeight:900,color:k.color,lineHeight:1}}>{k.value}</div>
              <div style={{fontSize:"0.6vw",color:"#64748b",letterSpacing:".1em",marginTop:"0.2vw"}}>{k.label}</div>
            </div>
          ))}
        </div>
        <div style={{textAlign:"right",flexShrink:0}}>
          <div style={{fontSize:"1.9vw",fontWeight:700,lineHeight:1,fontVariantNumeric:"tabular-nums"}}>{hora}</div>
          <div style={{fontSize:"0.65vw",color:"#64748b",textTransform:"capitalize",marginTop:"0.2vw"}}>{dataF}</div>
        </div>
      </div>

      {/* NAV */}
      <div style={{display:"flex",background:"#111827",borderBottom:"1px solid #1e293b",flexShrink:0}}>
        {["🚨 PRIORIDADES","✅ FECHAMENTOS","👤 RECRUTADORAS"].map((label,i) => (
          <button key={i} onClick={() => setSlide(i)} style={{
            flex:1,padding:"0.7vw 0",fontSize:"0.85vw",fontWeight:700,border:"none",cursor:"pointer",
            background:slide===i?"#0a0f1e":"transparent",
            color:slide===i?"#60a5fa":"#475569",
            borderBottom:slide===i?"3px solid #2563eb":"3px solid transparent",
            letterSpacing:".08em",transition:"all .2s",
          }}>{label}</button>
        ))}
      </div>

      {/* SLIDES */}
      {slide===0 && <Slide1/>}
      {slide===1 && <Slide2/>}
      {slide===2 && <Slide3/>}

      {/* BOTTOM BAR */}
      <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",background:"#111827",padding:"0 2vw",height:"5%",flexShrink:0,borderTop:"1px solid #1e293b",gap:"1vw",overflow:"hidden"}}>
        <div style={{display:"flex",gap:"0.8vw",overflow:"hidden",flex:1,alignItems:"center"}}>
          <span style={{fontSize:"0.65vw",color:"#475569",flexShrink:0,letterSpacing:".06em"}}>⚠ URGENTES:</span>
          {urgentes.slice(0,6).map((v,i) => (
            <span key={i} style={{fontSize:"0.65vw",background:"#1c0a0a",color:"#fca5a5",padding:"2px 10px",borderRadius:20,whiteSpace:"nowrap",flexShrink:0,border:"1px solid #450a0a"}}>
              {v.VAGA} · {v["DIAS EM ABERTO"]}d
            </span>
          ))}
        </div>
        <div style={{display:"flex",gap:"0.5vw",alignItems:"center",flexShrink:0}}>
          {[0,1,2].map(i => (
            <div key={i} onClick={() => setSlide(i)} style={{width:"0.55vw",height:"0.55vw",borderRadius:"50%",cursor:"pointer",background:slide===i?"#2563eb":"#1e293b",border:slide===i?"1px solid #60a5fa":"1px solid #334155",transition:"all .3s"}}/>
          ))}
          <span style={{fontSize:"0.6vw",color:"#334155",marginLeft:"0.5vw"}}>
            {lastUpdate?`Atualizado: ${lastUpdate.toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit"})}`:""}
          </span>
        </div>
      </div>
    </div>
  );
}
