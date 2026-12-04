"""Reservas del Rosario · Asly Acuña y equipo. Interfaz administrativa."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from pathlib import Path
import sqlite3
from cartera import Cartera, Pago, fecha, reporte

HOY = date.today().isoformat()


class Aplicacion:
    """Presenta cartera, operaciones e historial con recibos identificables."""
    def __init__(self, root, cartera):
        self.root, self.cartera = root, cartera
        root.title('Reservas del Rosario | Administración')
        root.geometry('1080x680')
        root.minsize(830, 550)
        estilo = ttk.Style()
        estilo.theme_use('clam')
        estilo.configure('.', font=('Segoe UI', 10))
        estilo.configure('Treeview', rowheight=31, background='white', fieldbackground='white')
        estilo.configure('Treeview.Heading', background='#dcebe8', foreground='#173e46', padding=7)
        estilo.configure('TButton', padding=(13, 7))
        banda = tk.Frame(root, bg='#143b47', padx=24, pady=16)
        banda.pack(fill='x')
        tk.Label(banda, text='Reservas del Rosario', font=('Georgia', 23), bg='#143b47', fg='white').pack(anchor='w')
        tk.Label(banda, text='Administración del condominio   /   Gestión de cartera', bg='#143b47', fg='#bbded7').pack(anchor='w')
        marco = ttk.Frame(root, padding=18)
        marco.pack(fill='both', expand=True)
        self.tabs = ttk.Notebook(marco)
        self.tabs.pack(fill='both', expand=True)
        self.resumen = self.pagina('Estado de cartera')
        self.hist = self.pagina('Historial y recibos')
        barra = ttk.Frame(self.resumen)
        barra.pack(fill='x')
        ttk.Label(barra, text='Fecha de corte').pack(side='left')
        self.corte = tk.StringVar(value=HOY)
        ttk.Entry(barra, textvariable=self.corte, width=13).pack(side='left', padx=8)
        ttk.Button(barra, text='Consultar', command=self.consultar).pack(side='left')
        self.total = tk.Label(self.resumen, anchor='w', bg='#e3f1ed', fg='#164d46', font=('Segoe UI', 13), padx=14, pady=13)
        self.total.pack(fill='x', pady=12)
        self.tabla = self.grilla(self.resumen, ['ID','Apartamento','Concepto','Saldo COP','Vencimiento'], [55,145,270,130,130])
        pie = ttk.Frame(self.resumen)
        pie.pack(fill='x', pady=10)
        for accion in ('Nuevo cargo','Registrar pago','Crear acuerdo'):
            ttk.Button(pie,text=accion,command=lambda a=accion:self.formulario(a)).pack(side='left', padx=3)
        self.log = self.grilla(self.hist, ['N.º','Apartamento','Movimiento','Concepto','Valor COP','Fecha','Origen'], [50,110,100,210,110,105,65])
        self.consultar()

    def pagina(self, titulo):
        p = ttk.Frame(self.tabs,padding=14)
        self.tabs.add(p,text=titulo)
        return p

    def grilla(self, padre, cols, anchos):
        caja = ttk.Frame(padre)
        caja.pack(fill='both',expand=True)
        t = ttk.Treeview(caja,columns=cols,show='headings', selectmode='browse')
        for c,a in zip(cols,anchos):
            t.heading(c,text=c)
            t.column(c,width=a,minwidth=35)
        scroll = ttk.Scrollbar(caja,command=t.yview)
        t.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        t.pack(fill='both',expand=True)
        return t

    def consultar(self):
        """Actualiza los saldos al corte y el historial completo."""
        try:
            corte = fecha(self.corte.get())
        except ValueError:
            return messagebox.showerror('Fecha inválida','Use AAAA-MM-DD.')
        eventos = self.cartera.eventos()
        filas = [f for f in reporte(eventos,corte) if f[3]]
        total = sum(f[3] for f in filas)
        vencido = sum(f[3] for f in filas if f[4]<corte)
        self.total.config(text=f'Pendiente   $ {total:,}       |       Vencido   $ {vencido:,}       |       Por vencer   $ {total-vencido:,}'.replace(',','.'))
        for t in (self.tabla,self.log):
            t.delete(*t.get_children())
        for f in filas:
            self.tabla.insert('', 'end', iid=str(f[0]), values=f)
        for n,a,t,c,v,d,_,o in reversed(eventos):
            self.log.insert('', 'end', values=(n,a,t,c,v,d,o or '—'))

    def formulario(self, accion):
        """Valida los campos y conserva el formulario cuando hay un error."""
        sel = self.tabla.selection()
        if accion != 'Nuevo cargo' and not sel:
            return messagebox.showinfo(accion,'Seleccione una obligación en la tabla.')
        win = tk.Toplevel(self.root)
        win.title(accion)
        win.transient(self.root)
        win.grab_set()
        box = ttk.Frame(win,padding=24)
        box.pack()
        ttk.Label(box,text=accion,font=('Georgia',18)).pack(anchor='w')
        if accion != 'Nuevo cargo':
            ttk.Label(box,text=' · '.join(str(x) for x in self.tabla.item(sel[0],'values')[1:4])).pack()
        campos = {'Nuevo cargo':[('Apartamento (torre y número)',''),('Concepto','Administración'),('Valor en pesos',''),('Fecha',HOY),('Vencimiento',HOY)],'Registrar pago':[('Valor en pesos',''),('Fecha',HOY)],'Crear acuerdo':[('Número de cuotas cada 30 días','2'),('Fecha del acuerdo',HOY),('Primer vencimiento',HOY)]}[accion]
        entradas = []
        for nombre,valor in campos:
            ttk.Label(box,text=nombre).pack(anchor='w',pady=(8,1))
            e = ttk.Entry(box,width=36)
            e.insert(0,valor)
            e.pack()
            entradas.append(e)
        def guardar():
            v = [e.get().strip() for e in entradas]
            aviso = 'Movimiento registrado.'
            try:
                if accion == 'Nuevo cargo':
                    self.cartera.registrar(v[0],v[1],int(v[2]),v[3],v[4])
                    dia = v[3]
                elif accion == 'Registrar pago':
                    origen, valor = int(sel[0]), int(v[0])
                    apto, concepto = self.tabla.item(sel[0], 'values')[1:3]
                    numero = self.cartera.aplicar(origen, v[1], pago=valor)
                    movimiento = Pago(numero, apto, concepto, valor, '', origen)
                    aviso = f'Recibo de pago\n{movimiento}'
                    dia = v[1]
                else:
                    self.cartera.aplicar(int(sel[0]),v[1],cuotas=int(v[0]),primero=v[2])
                    dia = v[1]
            except (ValueError, OverflowError, sqlite3.Error) as exc:
                return messagebox.showerror('Revise los datos',str(exc),parent=win)
            win.destroy()
            self.corte.set(dia)
            self.consultar()
            messagebox.showinfo(accion,aviso)
        ttk.Button(box,text='Guardar',command=guardar).pack(anchor='e',pady=(16,0))


if __name__ == '__main__':
    archivo = Path(__file__).with_name('condominio.sqlite3')
    cartera = Cartera(archivo)
    ventana = tk.Tk()
    Aplicacion(ventana,cartera)
    ventana.mainloop()
    cartera.db.close()

