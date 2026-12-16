// Fixtures exclusivas de pruebas; no son registros epidemiológicos reales.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ValidacionMensual } from "../components/ValidacionMensual.jsx";
import { pedir } from "../api.js";

vi.mock("../api.js", () => ({ pedir: vi.fn() }));

const fila = (mes, municipio, alerta, brote) => ({
  mes, municipio, alerta, brote, probabilidad_pct: alerta ? 70 : 10, casos: brote ? 40 : 2, limite_normal: 15,
});
const datos = {
  definicion_brote: "Definición exclusiva de test.",
  fuente: "Fuente exclusiva de test",
  predicciones: [
    fila("2019-01", "GUAYARAMERIN", true, true),
    fila("2019-01", "IXIAMAS", true, false),
    fila("2019-01", "PALOS BLANCOS", false, true),
    fila("2019-01", "SAN BUENAVENTURA", false, false),
    fila("2019-02", "IXIAMAS", true, true),
  ],
};

beforeEach(() => { vi.resetAllMocks(); pedir.mockResolvedValue(datos); });

describe("TASK-050", () => {
  it("consulta el endpoint de validación", async () => {
    render(<ValidacionMensual />);
    await screen.findByRole("table");
    expect(pedir).toHaveBeenCalledWith("/modelo/validacion-mensual");
  });

  it("distingue los cuatro resultados posibles", async () => {
    render(<ValidacionMensual />);
    expect(await screen.findByText("Avisó y hubo brote")).toBeInTheDocument();
    expect(screen.getByText("Avisó y no hubo brote")).toBeInTheDocument();
    expect(screen.getByText("No avisó y hubo brote")).toBeInTheDocument();
    expect(screen.getByText("No avisó y no hubo brote")).toBeInTheDocument();
  });

  it("resume todo el periodo, no solo el mes elegido", async () => {
    render(<ValidacionMensual />);
    const tarjeta = (await screen.findByText("Brotes detectados")).closest(".kpi");
    expect(tarjeta).toHaveTextContent("2 de 3");
  });

  it("cambia la tabla al elegir otro mes, sin volver a consultar", async () => {
    render(<ValidacionMensual />);
    await userEvent.selectOptions(await screen.findByLabelText("Mes"), "2019-02");
    expect(screen.getAllByRole("row")).toHaveLength(2);
    expect(screen.queryByText("Avisó y no hubo brote")).not.toBeInTheDocument();
    expect(pedir).toHaveBeenCalledTimes(1);
  });

  it("aclara que no es una predicción actual ni brotes declarados", async () => {
    render(<ValidacionMensual />);
    expect(await screen.findByText(/No es una predicción actual/)).toBeInTheDocument();
    expect(screen.getByText(/no son brotes declarados por la autoridad/)).toBeInTheDocument();
  });

  it("muestra el error y permite reintentar", async () => {
    pedir.mockRejectedValueOnce(new Error("Sin conexión de prueba"));
    render(<ValidacionMensual />);
    await userEvent.click(await screen.findByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("table")).toBeInTheDocument();
  });
});
