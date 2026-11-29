from django.urls import path
from . import document_views, floorplan_views, geojson, interest_views, registry_views, restructuring_views, views, workspace

urlpatterns = [
    path('registry/floor-plan/', floorplan_views.floorplan, name='floorplan'),
    path('workspace/', workspace.page, name='workspace'),
    path('api/workspace/parcels/', workspace.data, name='workspace_data'),
    path('api/workspace/parcels/<int:parcel_id>/buildings/', workspace.building_endpoint, name='workspace_building'),
    path('api/workspace/parcels/import-csv/', workspace.import_parcel_csv, name='workspace_import_csv'),
    path('api/workspace/parcels/new/', workspace.parcel_endpoint, name='workspace_new_parcel'),
    path('api/workspace/parcels/<int:parcel_id>/', workspace.parcel_endpoint, name='workspace_parcel'),
    path('registry/restructuring/', restructuring_views.restructurings, name='restructurings'),
    path('registry/restructuring/<uuid:reference>/', restructuring_views.restructuring_detail,
         name='restructuring_detail'),
    path('registry/analytics/', registry_views.analytics, name='registry_analytics'),
    path('registry/analytics/csv/', registry_views.analytics, {'download': True}, name='registry_analytics_csv'),
    path('registry/', registry_views.registry, name='registry'),
    path('registry/<uuid:reference>/documents/', document_views.documents, name='registry_documents'),
    path('registry/<uuid:reference>/documents/<uuid:document>/', document_views.download,
         name='registry_document_download'),
    path('registry/<uuid:reference>/interests/', interest_views.spatial_interests, name='spatial_interests'),
    path('registry/<uuid:reference>/', registry_views.detail, name='registration_detail'),
    path('passport/<uuid:reference>/pdf/', registry_views.passport, {'download': True}, name='passport_pdf'),
    path('passport/<uuid:reference>/', registry_views.passport, name='property_passport'),
    path('', views.dashboard_view, name='dashboard'),
    path('explorer-3d/', views.explorer_3d_view, name='explorer_3d'),
    path('ulpin-generator/', views.ulpin_generator_view, name='ulpin_generator'),
    path('certificate/<str:ulpin_3d>/', views.bhu_aadhaar_card_view, name='bhu_aadhaar_card'),
    path('spatial-audit/', views.spatial_audit_view, name='spatial_audit'),
    path('search/', views.public_search_view, name='public_search'),
    path('parcel-builder/', views.parcel_builder_view, name='parcel_builder'),
    path('officer-login/', views.officer_login_view, name='officer_login'),
    path('officer-logout/', views.officer_logout_view, name='officer_logout'),
    
    path('parcels/<int:parcel_id>/csv/', geojson.export_parcel_csv, name='export_parcel_csv'),
    path('parcels/<int:parcel_id>/kml/', geojson.export_parcel_kml, name='export_parcel_kml'),
    path('parcels/<int:parcel_id>/geojson/', geojson.export_parcel, name='export_parcel_geojson'),
    path('api/batch-schedule/', views.api_batch_schedule, name='api_batch_schedule'),

    # API endpoints
    path('api/parcels/<int:parcel_id>/3d-data/', views.api_parcel_3d_data, name='api_parcel_3d_data'),
    path('api/generate-ulpin-3d/', views.api_generate_ulpin_3d, name='api_generate_ulpin_3d'),
    path('api/verify-ulpin/<str:ulpin_3d>/', views.api_verify_ulpin, name='api_verify_ulpin'),
]
