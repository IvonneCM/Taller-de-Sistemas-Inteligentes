import { useCallback, useId, useState } from "react";
import { pedir } from "../api.js";
import { formatearPorcentaje, nombreZona } from "../format.js";
import { useCarga } from "../useCarga.js";
import { Cargando, ErrorCarga, Vacio } from "./Estado.jsx";

const MESES = [
  "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
  "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
];

function nombreMes(clave) {
  const [anio, mes] = clave.split("-");
  return `${MESES[Number(mes) - 1]} ${anio}`;
}

function resultado({ alerta, brote }) {
  if (alerta && brote) return { texto: "Acertó", color: "bajo", detalle: "Avisó y hubo brote" };
  if (alerta) return { texto: "Falsa alarma", color: "medio", detalle: "Avisó y no hubo brote" };
  if (brote) return { texto: "No detectado", color: "neutro", detalle: "No avisó y hubo brote" };
  return { texto: "Acertó", color: "bajo", detalle: "No avisó y no hubo brote" };
}

function Indicador({ titulo, valor, detalle, clase = "" }) {
  return (
    <div className={`tarjeta kpi ${clase}`}>
      <span className="titulo-kpi">{titulo}</span>
      <span className="valor">{valor}</span>
      <span className="nota">{detalle}</span>
    </div>
  );
}

function Fila({ f }) {
  const { texto, color, detalle } = resultado(f);
  return (
    <tr>
      <th scope="row">{nombreZona(f.municipio)}</th>
      <td>
        <strong>{f.alerta ? "Avisa brote" : "No avisa"}</strong>
        <div className={`barra-valor riesgo-${f.alerta ? "alto" : "bajo"}`} aria-hidden="true">
          <span style={{ display: "block", height: "100%", width: `${f.probabilidad_pct}%` }} />
        </div>
        <span className="nota numero sin-corte">{formatearPorcentaje(f.probabilidad_pct)} de probabilidad</span>
      </td>
      <td>
        <strong>{f.brote ? "Hubo brote" : "No hubo brote"}</strong>
        <div className="nota">{f.casos} {f.casos === 1 ? "caso" : "casos"} · lo normal, hasta {Math.round(f.limite_normal)}</div>
      </td>
      <td>
        <span className={`insignia ${color === "neutro" ? "neutra" : `riesgo-${color}`}`}>{texto}</span>
        <div className="nota">{detalle}</div>
      </td>
    </tr>
  );
}

function resumir(filas) {
  const brotes = filas.filter((f) => f.brote).length;
  const alertas = filas.filter((f) => f.alerta).length;
  const aciertos = filas.filter((f) => f.alerta && f.brote).length;
  return { brotes, alertas, aciertos };
}

/** TASK-050 (REQ-016): qué habría dicho el modelo mensual en 2019-2021 y qué pasó. */
export function ValidacionMensual() {
  const id = useId();
  const carga = useCarga(useCallback(() => pedir("/modelo/validacion-mensual"), []), []);
  const [elegido, setElegido] = useState(null);

  if (carga.fase === "cargando") return <Cargando etiqueta="Cargando la validación" />;
  if (carga.fase === "error") return <ErrorCarga error={carga.error} alReintentar={carga.recargar} titulo="No se pudo cargar la validación" />;

  const { predicciones, definicion_brote: definicion, fuente } = carga.datos;
  if (!predicciones.length) return <Vacio titulo="No hay predicciones de validación" />;

  const meses = [...new Set(predicciones.map((p) => p.mes))].sort();
  const mes = elegido ?? meses[0];
  const filas = predicciones.filter((p) => p.mes === mes);
  const total = resumir(predicciones);

  return (
    <section className="pagina-estrecha aparece" aria-label="Validación histórica">
      <div className="aviso">
        <h3>Validación histórica del modelo mensual</h3>
        <p>
          Qué habría dicho el modelo entre {nombreMes(meses[0]).toLowerCase()} y {nombreMes(meses.at(-1)).toLowerCase()},
          años que no usó para entrenar. No es una predicción actual y no genera alertas ni campañas.
        </p>
      </div>
      <div className="kpis">
        <Indicador titulo="Brotes detectados" valor={`${total.aciertos} de ${total.brotes}`} detalle="en todo el periodo" />
        <Indicador titulo="Alertas acertadas" valor={formatearPorcentaje(total.alertas ? Math.round((100 * total.aciertos) / total.alertas) : 0)} detalle={`${total.aciertos} de ${total.alertas} alertas. Objetivo: 75 %`} />
        <Indicador titulo="Falsas alarmas" valor={total.alertas - total.aciertos} detalle="avisó y no hubo brote" clase="kpi-medio" />
        <Indicador titulo="No detectados" valor={total.brotes - total.aciertos} detalle="hubo brote y no avisó" />
      </div>
      <div className="campo">
        <label htmlFor={`${id}-mes`}>Mes</label>
        <select id={`${id}-mes`} value={mes} onChange={(e) => setElegido(e.target.value)}>
          {meses.map((m) => <option key={m} value={m}>{nombreMes(m)}</option>)}
        </select>
      </div>
      <div className="tarjeta tabla-contenedor">
        <table className="tabla">
          <caption>Predicción para {nombreMes(mes).toLowerCase()}, hecha al cierre del mes anterior</caption>
          <thead><tr>
            <th scope="col">Municipio</th><th scope="col">El modelo dijo</th>
            <th scope="col">Qué pasó</th><th scope="col">Resultado</th>
          </tr></thead>
          <tbody>{filas.map((f) => <Fila key={f.municipio} f={f} />)}</tbody>
        </table>
      </div>
      <div className="aviso">
        <h3>Cómo leerla</h3>
        <p><strong>Qué cuenta como brote:</strong> {definicion}</p>
        <p>Los brotes están calculados con esa regla; no son brotes declarados por la autoridad.</p>
        <p>Fuente: {fuente}</p>
      </div>
    </section>
  );
}
