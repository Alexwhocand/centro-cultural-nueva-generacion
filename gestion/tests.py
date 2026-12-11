from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from cuentas.roles import ADMIN, COORDINACION, PROFESOR, RECEPCION, rol_de

from .models import Configuracion

User = get_user_model()
CLAVE = "ClaveSegura#2026"


class GestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuarios = []
        for i, rol in enumerate((ADMIN, COORDINACION, RECEPCION, PROFESOR)):
            usuario = User.objects.create_user(f"usuario{i}", password=CLAVE)
            usuario.groups.add(Group.objects.get(name=rol))
            cls.usuarios.append(usuario)

    def test_roles_operativos_no_pueden_abrir_gestion(self):
        rutas = (
            ("gestion", ()), ("gestion_marca", ()), ("gestion_catalogos", ()),
            ("gestion_categoria_nueva", ()), ("gestion_categoria", (1,)),
            ("gestion_tipo_nuevo", ()), ("gestion_tipo", (1,)),
            ("gestion_catalogo_eliminar", ("categoria", 1)), ("gestion_reglas", ()),
            ("gestion_usuarios", ()), ("gestion_usuario", (1,)),
            ("gestion_usuario_activar", (1,)), ("gestion_usuario_clave", (1,)),
            ("gestion_usuario_desvincular", (1,)), ("gestion_accesos", ()),
        )
        administracion = next(u for u in self.usuarios if rol_de(u) == ADMIN)
        operativos = [u for u in self.usuarios if u != administracion]

        self.client.force_login(administracion)
        self.assertEqual(self.client.get(reverse("gestion_usuarios")).status_code, 200)
        respuesta = self.client.post(reverse("gestion_usuarios"), {
            "username": "nuevo_usuario",
            "first_name": "Nuevo",
            "last_name": "Usuario",
            "email": "nuevo@centro.pe",
            "rol": RECEPCION,
            "password": CLAVE,
        })
        self.assertRedirects(respuesta, reverse("gestion_usuarios"))
        self.assertTrue(User.objects.filter(username="nuevo_usuario", groups__name=RECEPCION).exists())

        for usuario in operativos:
            self.client.force_login(usuario)
            for nombre, args in rutas:
                if nombre == "gestion_usuario_activar":
                    continue
                self.assertEqual(self.client.get(reverse(nombre, args=args)).status_code, 403,
                                 f"{usuario} → {nombre}")
            self.assertEqual(self.client.post(reverse("gestion_usuario_activar", args=[1])).status_code, 403,
                             f"{usuario} → gestion_usuario_activar")

    def test_roles_del_caso_no_pueden_modificar_ajustes_ni_usuarios(self):
        administracion = next(u for u in self.usuarios if rol_de(u) == ADMIN)
        for usuario in (u for u in self.usuarios if u != administracion):
            self.client.force_login(usuario)
            respuesta = self.client.post(reverse("gestion_marca"), {
                "nombre": "Nombre no autorizado", "color_primario": "#AA0000",
            })
            self.assertEqual(respuesta.status_code, 403)
            respuesta = self.client.post(reverse("gestion_usuarios"), {
                "username": "nuevo", "first_name": "Nuevo", "rol": RECEPCION, "password": CLAVE,
            })
            self.assertEqual(respuesta.status_code, 403)
            self.assertFalse(User.objects.filter(username="nuevo").exists())
        self.assertNotEqual(Configuracion.actual().nombre, "Nombre no autorizado")

    def test_administracion_puede_desactivar_usuarios_sin_ver_superusuario(self):
        admin = next(u for u in self.usuarios if rol_de(u) == ADMIN)
        superusuario = User.objects.create_superuser("root_tecnico", password=CLAVE)
        objetivo = User.objects.create_user("docente", password=CLAVE)
        objetivo.groups.add(Group.objects.get(name=PROFESOR))
        self.client.force_login(admin)

        respuesta = self.client.get(reverse("gestion_usuarios"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "docente")
        self.assertNotContains(respuesta, superusuario.username)

        respuesta = self.client.post(reverse("gestion_usuario_activar", args=[objetivo.pk]))
        self.assertRedirects(respuesta, reverse("gestion_usuarios"))
        objetivo.refresh_from_db()
        self.assertFalse(objetivo.is_active)

        respuesta = self.client.post(reverse("gestion_usuario_activar", args=[superusuario.pk]))
        self.assertEqual(respuesta.status_code, 404)

        respuesta = self.client.post(reverse("gestion_usuario_activar", args=[admin.pk]))
        self.assertRedirects(respuesta, reverse("gestion_usuarios"))
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)

    def test_configuracion_unica(self):
        Configuracion.actual()
        Configuracion(nombre="otra").save()
        self.assertEqual(Configuracion.objects.count(), 1)
