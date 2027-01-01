from django.contrib.auth import login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from concert.forms import LoginForm, SignUpForm
from concert.models import Concert, ConcertAttending

import requests as req

# Create your views here.


def signup(request):
    form = SignUpForm()

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if (
            not username
            or not password
            or len(username) > 100
            or len(password) > 50
        ):
            return render(
                request,
                "signup.html",
                {
                    "form": form,
                    "message": "Invalid username or password",
                },
            )

        if User.objects.filter(username=username).exists():
            return render(
                request,
                "signup.html",
                {
                    "form": form,
                    "message": "user already exist",
                },
            )

        try:
            User._meta.get_field("username").run_validators(username)

            validate_password(
                password,
                user=User(username=username),
            )

        except ValidationError as error:
            return render(
                request,
                "signup.html",
                {
                    "form": form,
                    "message": " ".join(error.messages),
                },
            )

        try:
            with transaction.atomic():
                user = User.objects.create(
                    username=username,
                    password=make_password(password),
                )

        except IntegrityError:
            if User.objects.filter(username=username).exists():
                return render(
                    request,
                    "signup.html",
                    {
                        "form": form,
                        "message": "user already exist",
                    },
                )

            raise

        login(request, user)

        return HttpResponseRedirect(reverse("index"))

    return render(
        request,
        "signup.html",
        {"form": form},
    )


def index(request):
    return render(request, "index.html")


def songs(request):
    songs = {
        "songs": [
            {
                "id": 1,
                "title": "duis faucibus accumsan odio curabitur convallis",
                "lyrics": (
                    "Morbi non lectus. Aliquam sit amet diam in magna "
                    "bibendum imperdiet. Nullam orci pede, venenatis "
                    "non, sodales sed, tincidunt eu, felis."
                ),
            },
        ],
    }

    return render(
        request,
        "songs.html",
        {"songs": songs["songs"]},
    )


def photos(request):
    photos = [
        {
            "id": 1,
            "pic_url": "https://dummyimage.com/136x100.png/5fa2dd/ffffff",
            "event_country": "United States",
            "event_state": "District of Columbia",
            "event_city": "Washington",
            "event_date": "11/16/2022",
        },
    ]

    return render(
        request,
        "photos.html",
        {"photos": photos},
    )


def login_view(request):
    form = LoginForm(
        request,
        data=request.POST if request.method == "POST" else None,
    )

    form.fields["password"].strip = False

    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())

        return HttpResponseRedirect(reverse("index"))

    return render(
        request,
        "login.html",
        {"form": form},
    )


def logout_view(request):
    logout(request)

    return HttpResponseRedirect(reverse("login"))


def concerts(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect(reverse("login"))

    lst_of_concert = []

    for item in Concert.objects.all():
        record = item.attendee.filter(
            user=request.user,
        ).first()

        status = record.attending if record is not None else "-"

        lst_of_concert.append({
            "concert": item,
            "status": status,
        })

    return render(
        request,
        "concerts.html",
        {"concerts": lst_of_concert},
    )


def concert_detail(request, id):
    if not request.user.is_authenticated:
        return HttpResponseRedirect(reverse("login"))

    obj = get_object_or_404(Concert, pk=id)

    record = obj.attendee.filter(
        user=request.user,
    ).first()

    status = record.attending if record is not None else "-"

    return render(
        request,
        "concert_detail.html",
        {
            "concert_details": obj,
            "status": status,
            "attending_choices": ConcertAttending.AttendingChoices.choices,
        },
    )


def concert_attendee(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect(reverse("index"))

    if request.method != "POST":
        return HttpResponseRedirect(reverse("concerts"))

    try:
        concert_id = int(request.POST.get("concert_id", ""))

    except (TypeError, ValueError):
        return HttpResponseBadRequest("Invalid concert ID")

    attendee_status = request.POST.get("attendee_choice")

    if attendee_status not in ConcertAttending.AttendingChoices.values:
        return HttpResponseBadRequest("Invalid attendance status")

    concert = get_object_or_404(
        Concert,
        pk=concert_id,
    )

    ConcertAttending.objects.update_or_create(
        concert=concert,
        user=request.user,
        defaults={"attending": attendee_status},
    )

    return HttpResponseRedirect(reverse("concerts"))
