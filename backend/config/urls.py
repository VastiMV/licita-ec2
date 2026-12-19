"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('apps.accounts.urls')),
    path('api/usuarios/', include('apps.accounts.urls_usuarios')),
    path('api/licitacoes/', include('apps.licitacoes.urls')),
    path('api/armazenamento/', include('apps.armazenamento.urls')),
    path('api/documentos/', include('apps.documentos.urls')),
    path('api/empresas/', include('apps.empresas.urls')),
    path('api/fornecedores/', include('apps.fornecedores.urls')),
    path('api/produtos/', include('apps.produtos.urls')),
    path('api/cotador/', include('apps.cotador.urls')),
    path('api/propostas/', include('apps.propostas.urls')),
    path('api/sentinela/', include('apps.sentinela.urls')),
    path('api/notificacoes/', include('apps.notificacoes.urls')),
    path('api/financeiro/', include('apps.financeiro.urls')),
]
