from django.urls import path

from review import views

urlpatterns = [
    path("", views.overview),
    path("new/", views.new_review),
    path("p/<str:project_id>/", views.show, name="workspace"),
    path("p/<str:project_id>/details/", views.details, name="details"),
    path("p/<str:project_id>/components/", views.link_components, name="components"),
    path("p/<str:project_id>/run/", views.run_view, name="run"),
    path("p/<str:project_id>/run/start/", views.run_checks),
    path("p/<str:project_id>/export/", views.export_view, name="export"),
    path("p/<str:project_id>/export/complete/", views.complete),
    path("p/<str:project_id>/proof/", views.proof_view, name="proof"),
    path("p/<str:project_id>/proof/save/", views.proof_save),
    path("p/<str:project_id>/proof/report/", views.proof_report),
    path("p/<str:project_id>/progress/", views.progress),
    path("p/<str:project_id>/save/", views.save),
    path("p/<str:project_id>/report/", views.make_report),
    path("p/<str:project_id>/open/", views.open_file),
    path("p/<str:project_id>/media/<str:name>", views.media),
    path("p/<str:project_id>/new-round/", views.new_round),
    path("p/<str:project_id>/reimport/", views.reimport),
    path("p/<str:project_id>/discard/", views.discard),
    path("p/<str:project_id>/restore/", views.restore),
    path("about/checks/", views.about_checks),
    path("about/app/", views.about_app),
    path("favicon.ico", views.favicon, {"name": "favicon.ico"}),
    path("favicon.svg", views.favicon, {"name": "favicon.svg"}),
]
