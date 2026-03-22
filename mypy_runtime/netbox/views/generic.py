from django.views.generic import DetailView, ListView


class ObjectListView(ListView):
    table = None


class ObjectView(DetailView):
    pass
