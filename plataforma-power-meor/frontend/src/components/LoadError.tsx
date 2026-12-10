/* Pantalla cuando una presentación no se puede abrir: explica la causa probable y da salida. */
import { ArrowLeft, ListChecks } from "lucide-react";
import { Link } from "react-router-dom";

export function LoadError({ message }: { message: string }) {
  const missing = /no existe/i.test(message);
  return (
    <div className="page">
      <div className="empty load-error">
        <h3>{missing ? "Esta presentación ya no está disponible" : "No se pudo abrir la presentación"}</h3>
        <p>{missing ? "Puede que la hayan eliminado o que el enlace esté incompleto. Si la necesita, avise a un administrador de Power Meor." : message}</p>
        <div className="tool-row">
          <Link to="/presentaciones" className="btn btn-primary"><ArrowLeft size={16} /> Ir a presentaciones</Link>
          <Link to="/pendientes" className="btn btn-outline"><ListChecks size={16} /> Mis pendientes</Link>
        </div>
      </div>
    </div>
  );
}
