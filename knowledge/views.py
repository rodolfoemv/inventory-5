from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from accounts.decorators import captura_required
from .models import KBCategory, Article
from .forms import ArticleForm

@login_required
def article_list(request):
    categories = KBCategory.objects.all()
    articles = Article.objects.filter(is_published=True).select_related('category','author')
    q = request.GET.get('q', '')
    cat = request.GET.get('category', '')
    if q: articles = articles.filter(Q(title__icontains=q)|Q(content__icontains=q)|Q(tags__icontains=q))
    if cat: articles = articles.filter(category_id=cat)
    return render(request, 'knowledge/list.html', {'categories': categories, 'articles': articles, 'q': q, 'cat_filter': cat})

@login_required
def article_detail(request, pk):
    article = get_object_or_404(Article, pk=pk)
    article.views_count += 1
    article.save(update_fields=['views_count'])
    return render(request, 'knowledge/detail.html', {'article': article})

@login_required
@captura_required
def article_create(request):
    if request.method == 'POST':
        form = ArticleForm(request.POST)
        if form.is_valid():
            a = form.save(commit=False)
            a.author = request.user
            a.save()
            messages.success(request, 'Artículo creado.')
            return redirect('knowledge:list')
    else:
        form = ArticleForm()
    return render(request, 'knowledge/form.html', {'form': form, 'title': 'Nuevo Artículo'})

@login_required
@captura_required
def article_edit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if request.method == 'POST':
        form = ArticleForm(request.POST, instance=article)
        if form.is_valid():
            form.save()
            messages.success(request, 'Artículo actualizado.')
            return redirect('knowledge:detail', pk=pk)
    else:
        form = ArticleForm(instance=article)
    return render(request, 'knowledge/form.html', {'form': form, 'title': 'Editar Artículo'})

@login_required
def article_vote(request, pk):
    """Vote on article helpfulness."""
    if request.method == 'POST':
        article = get_object_or_404(Article, pk=pk)
        vote = request.POST.get('vote')
        if vote == 'helpful':
            article.helpful_count += 1
        elif vote == 'not_helpful':
            article.not_helpful_count += 1
        article.save(update_fields=['helpful_count','not_helpful_count'])
        return JsonResponse({'helpful': article.helpful_count, 'not_helpful': article.not_helpful_count})
    return JsonResponse({'error': 'POST required'}, status=400)
