from django import forms
from .models import Product, Category

FIELD_CSS = 'w-full border border-gray-200 rounded-lg px-3 py-2.5 text-[13px] focus:outline-none focus:border-[#2A55E5] focus:ring-1 focus:ring-[#2A55E5]'


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            'name', 'category', 'description', 'price',
            'compare_price', 'stock', 'unit', 'status',
        ]
        widgets = {
            'name':          forms.TextInput(attrs={'class': FIELD_CSS, 'placeholder': 'Nom du produit'}),
            'category':      forms.Select(attrs={'class': FIELD_CSS}),
            'description':   forms.Textarea(attrs={'class': FIELD_CSS, 'rows': 4}),
            'price':         forms.NumberInput(attrs={'class': FIELD_CSS, 'placeholder': 'Prix en FCFA'}),
            'compare_price': forms.NumberInput(attrs={'class': FIELD_CSS, 'placeholder': 'Ancien prix (optionnel)'}),
            'stock':         forms.NumberInput(attrs={'class': FIELD_CSS}),
            'unit':          forms.TextInput(attrs={'class': FIELD_CSS, 'placeholder': 'kg, sac, unité...'}),
            'status':        forms.Select(attrs={'class': FIELD_CSS}),
        }