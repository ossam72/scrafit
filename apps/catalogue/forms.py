from django import forms
from .models import Product, Category


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            'name', 'category', 'description', 'price',
            'compare_price', 'stock', 'unit', 'status',
        ]
        widgets = {
            'name':          forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du produit'}),
            'category':      forms.Select(attrs={'class': 'form-select'}),
            'description':   forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'price':         forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Prix en FCFA'}),
            'compare_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ancien prix (optionnel)'}),
            'stock':         forms.NumberInput(attrs={'class': 'form-control'}),
            'unit':          forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'kg, sac, unité...'}),
            'status':        forms.Select(attrs={'class': 'form-select'}),
        }