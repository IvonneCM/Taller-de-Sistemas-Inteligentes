/** Advertencia M-20 (docs/risk_register.md): va en toda pantalla que ordene municipios por el modelo. */
export function AvisoRanking() {
  return (
    <div className="aviso" role="note">
      <h3>El orden entre municipios todavía no es confiable</h3>
      <p>
        Con los datos actuales, un municipio con pocos casos puede aparecer por encima de otro con
        muchos. Use este orden solo como referencia y contrástelo con los casos observados.
      </p>
    </div>
  );
}
