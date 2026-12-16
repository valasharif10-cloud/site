from .forms import OrderForm
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
import requests
from decimal import Decimal
from django.conf import settings
from .cart import *
from django.shortcuts import render, redirect, get_object_or_404
from .models import Product, Category, Order
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm,UserCreationForm
from django.contrib.auth import authenticate,login,logout
def index(request):
    products = Product.objects.all()
    return render(request, 'index.html', {'p': products})
def product(request, pk):
    p = Product.objects.all()
    product = Product.objects.get(pk=pk)
    return render(request, 'product.html', {'pro': product,'p':p})
def category(request):
    categories = Category.objects.all()
    return render(request, 'category.html', {'c': categories})
def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "اکانت شما ساخته شد")
            return redirect('index')
        else:
            form = UserCreationForm()
            messages.success(request, "یوزرنیم یا پسورد را دوباره وارد کنید")
            return render(request, 'signup.html', {'form': form})
    else:
        return render(request, 'signup.html')
def login_user(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('index')
        else:
            form = AuthenticationForm(request)
            return render(request, 'login.html' ,{'form': form})
    else:
        return render(request, 'login.html')

def logout_user(request):
    logout(request)
    messages.success(request, "با موفقیت از حساب خود خارج شدید")
    return redirect('index')


@login_required(login_url='no_login')
def cart_summary(request):
    cart = Cart(request)

    items = list(cart)
    total = cart.get_total_price()

    return render(request, 'cart.html', {
        'items': items,
        'total': total
    })

@login_required(login_url='no_login')
@require_POST
def cart_add(request):
    product_id = request.POST.get('product_id')
    quantity = request.POST.get('quantity', 1)

    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        messages.error(request, 'تعداد نامعتبر است.')
        return redirect('cart_summary')

    if quantity < 1:
        messages.error(request, 'تعداد باید حداقل یک باشد.')
        return redirect('cart_summary')

    product = get_object_or_404(Product, id=product_id)

    cart = Cart(request)
    cart.add(product, quantity)

    messages.success(request, 'محصول به سبد خرید اضافه شد.')

    return redirect('cart_summary')

@login_required(login_url='no_login')
@require_POST
def cart_delete(request, product_id):
    cart = Cart(request)

    cart.delete(product_id)

    messages.success(request, 'محصول از سبد خرید حذف شد.')

    return redirect('cart_summary')

@login_required(login_url='no_login')
@require_POST
def cart_update(request):
    cart = Cart(request)

    product_id = request.POST.get('product_id')

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        messages.error(request, 'تعداد نامعتبر است.')
        return redirect('cart_summary')

    if quantity < 1:
        messages.error(request, 'تعداد باید حداقل یک باشد.')
    else:
        cart.update(product_id, quantity)
        messages.success(request, 'تعداد محصول تغییر کرد.')

    return redirect('cart_summary')

@login_required(login_url='no_login')
def checkout(request):
    cart = Cart(request)
    items = list(cart)
    total = cart.get_total_price()
    if not items:
        messages.error(request, 'سبد خرید شما خالی است.')
        return redirect('cart_summary')
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            products = []
            for item in items:
                products.append({
                    'product_id': item['product'].id,
                    'name': item['product'].name,
                    'quantity': item['quantity'],
                    'price': str(item['price'])
                })
            order = Order.objects.create(
                name=data['first_name'],
                last_name=data['last_name'],
                address=data['address'],
                ostan=data['province'],
                city=data['city'],
                postal_code=data['postal_code'],
                phone=data['phone'],
                products=products,
                total_price=total
            )
            amount = int(Decimal(str(total)))
            payment_data = {
                'merchant_id': settings.ZARINPAL_MERCHANT_ID,
                'amount': amount,
                'currency': 'IRT',
                'description': f'سفارش شماره {order.id} از VISION STORE',
                'callback_url': request.build_absolute_uri(
                    '/verify/'
                ),
                'metadata': {
                    'mobile': data['phone'],
                    'order_id': str(order.id)
                }
            }
            try:
                response = requests.post(
                    'https://payment.zarinpal.com/pg/v4/payment/request.json',
                    json=payment_data,
                    timeout=20
                )
                result = response.json()

                if result['data']['code'] == 100:
                    authority = result['data']['authority']

                    order.authority = authority
                    order.save(update_fields=['authority'])

                    payment_url = (
                        'https://payment.zarinpal.com/pg/StartPay/'
                        + authority
                    )

                    return redirect(payment_url)
                messages.error(
                    request,
                    'درخواست پرداخت ناموفق بود.'
                )
                order.delete()
            except requests.RequestException:
                messages.error(
                    request,
                    'ارتباط با درگاه پرداخت برقرار نشد.'
                )
                order.delete()
    else:
        form = OrderForm()
    return render(request, 'checkout.html', {
        'items': items,
        'total': total,
        'form': form
    })
@login_required(login_url='no_login')
def verify(request):
    authority = request.GET.get('Authority')
    status = request.GET.get('Status')

    if status != 'OK' or not authority:
        messages.error(request, 'پرداخت لغو شد یا ناموفق بود.')
        return redirect('cart_summary')

    try:
        order = Order.objects.get(authority=authority)
    except Order.DoesNotExist:
        messages.error(request, 'سفارش پیدا نشد.')
        return redirect('index')

    # اگر قبلاً تأیید شده، دوباره پرداخت را ثبت نکن
    if order.ref_id:
        messages.success(request, 'این سفارش قبلاً پرداخت شده است.')
        return redirect('index')

    amount = int(Decimal(str(order.total_price)))

    verify_data = {
        'merchant_id': settings.ZARINPAL_MERCHANT_ID,
        'amount': amount,
        'authority': authority
    }

    try:
        response = requests.post(
            'https://payment.zarinpal.com/pg/v4/payment/verify.json',
            json=verify_data,
            timeout=20
        )

        result = response.json()
        code = result['data']['code']

        if code in [100, 101]:
            order.ref_id = result['data']['ref_id']
            order.save(update_fields=['ref_id'])

            request.session['cart'] = {}

            messages.success(
                request,
                'پرداخت با موفقیت انجام شد.'
            )

            return redirect('index')

        messages.error(request, 'پرداخت تأیید نشد.')

    except requests.RequestException:
        messages.error(request, 'خطا در ارتباط با زرین‌پال.')

    return redirect('cart_summary')
def no_login(request):
    return render(request, 'no_login.html')
def category_de(request, pk):
    c = Category.objects.get(pk = pk)
    products = Product.objects.filter(category = c)
    return render(request, 'category_de.html', {
        'c': c,
        'p': products
    })

