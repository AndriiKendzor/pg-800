from django.urls import path

from . import views

urlpatterns = [
    path("", views.agent_home, name="agent_home"),
    path("queries/", views.queries_list, name="agent_queries"),
    path("queries/<int:query_id>/", views.query_detail, name="agent_query_detail"),
    path("queries/<int:query_id>/delete/", views.query_delete, name="agent_query_delete"),
    path("save/", views.save_query, name="agent_save"),
    path("run/", views.run_sql, name="agent_run"),
    path("fetch/", views.fetch_more, name="agent_fetch"),
    path("chat/sessions/", views.chat_sessions, name="agent_chat_sessions"),
    path("chat/new/", views.chat_new, name="agent_chat_new"),
    path("chat/<uuid:session_id>/messages/", views.chat_messages, name="agent_chat_messages"),
    path("chat/<uuid:session_id>/send/", views.chat_send, name="agent_chat_send"),
    path("chat/<uuid:session_id>/delete/", views.chat_delete, name="agent_chat_delete"),
]

