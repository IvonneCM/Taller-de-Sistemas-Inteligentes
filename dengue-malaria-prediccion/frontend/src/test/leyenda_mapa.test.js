// La leyenda del mapa va debajo del mapa en celular y conserva su posición en escritorio.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const app = readFileSync(resolve(process.cwd(), "src/styles/app.css"), "utf8");
const panel = readFileSync(resolve(process.cwd(), "src/styles/panel.css"), "utf8");

describe("leyenda del mapa", () => {
  const inicio = app.indexOf("@media (max-width: 63.99rem)");
  const movil = app.slice(inicio, app.indexOf("@media (min-width: 64rem)", inicio));

  it("en celular deja de flotar sobre el mapa y no limita el ancho de la nota", () => {
    expect(movil).toMatch(/\.leyenda-mapa\s*\{[^}]*position:\s*static/);
    expect(movil).toMatch(/\.nota-leyenda\s*\{[^}]*max-width:\s*none/);
    expect(movil).toMatch(/\.mapa-contenedor\s*\{[^}]*height:\s*auto/);
  });

  it("en escritorio sigue flotando arriba a la derecha", () => {
    expect(panel).toMatch(/\.leyenda-mapa\s*\{[^}]*position:\s*absolute[^}]*right:[^}]*top:/);
  });

  it("no usa estilos en línea para la posición", () => {
    const jsx = readFileSync(resolve(process.cwd(), "src/components/MapaZonas.jsx"), "utf8");
    expect(jsx).not.toMatch(/leyenda-mapa[^>]*style=/);
  });
});
