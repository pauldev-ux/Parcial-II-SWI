import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FormRendererComponent } from './form-renderer/form-renderer.component';
import { DocumentosPanelComponent } from './documentos-panel/documentos-panel.component';

/**
 * Módulo compartido con componentes reutilizables entre páginas
 * (renderizador de formularios dinámicos y panel de gestión documental).
 */
@NgModule({
  declarations: [FormRendererComponent, DocumentosPanelComponent],
  imports: [CommonModule, FormsModule],
  exports: [FormRendererComponent, DocumentosPanelComponent]
})
export class SharedModule {}
