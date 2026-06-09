import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { SharedModule } from '../../components/shared.module';
import { PoliticasComponent } from './politicas.component';
import { PoliticaEditorComponent } from './editor/politica-editor.component';
import { PoliticaDetalleComponent } from './detalle/politica-detalle.component';

@NgModule({
  declarations: [
    PoliticasComponent,
    PoliticaEditorComponent,
    PoliticaDetalleComponent
  ],
  imports: [
    CommonModule,
    FormsModule,
    SharedModule,
    RouterModule.forChild([
      { path: '', component: PoliticasComponent },
      { path: 'crear', component: PoliticaEditorComponent },
      { path: ':id', component: PoliticaDetalleComponent },
      { path: ':id/editar', component: PoliticaEditorComponent }
    ])
  ]
})
export class PoliticasModule {}
