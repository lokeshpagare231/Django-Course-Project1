from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from .models import Course, Lesson, Enrollment, Question, Choice, Submission
import logging

logger = logging.getLogger(__name__)


def registration_request(request):
    context = {}
    if request.method == 'GET':
        return render(request, 'onlinecourse/user_registration_bootstrap.html', context)
    elif request.method == 'POST':
        username = request.POST['username']
        password = request.POST['psw']
        first_name = request.POST['firstname']
        last_name = request.POST['lastname']
        user_exist = False
        try:
            User.objects.get(username=username)
            user_exist = True
        except Exception:
            logger.error("New user")
        if not user_exist:
            user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                password=password,
            )
            login(request, user)
            return redirect('onlinecourse:index')
        else:
            context['message'] = "User already exists."
            return render(request, 'onlinecourse/user_registration_bootstrap.html', context)


def login_request(request):
    context = {}
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['psw']
        user = authenticate(username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('onlinecourse:index')
        else:
            context['message'] = "Invalid username or password."
            return render(request, 'onlinecourse/user_login_bootstrap.html', context)
    else:
        return render(request, 'onlinecourse/user_login_bootstrap.html', context)


def logout_request(request):
    logout(request)
    return redirect('onlinecourse:index')


def index(request):
    courses = Course.objects.all()
    for course in courses:
        if request.user.is_authenticated:
            course.is_enrolled = Enrollment.objects.filter(user=request.user, course=course).exists()
    context = {'courses': courses}
    return render(request, 'onlinecourse/course_list_bootstrap.html', context)


def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if request.user.is_authenticated:
        user = request.user
        enrollment, _ = Enrollment.objects.get_or_create(user=user, course=course)
        return HttpResponseRedirect(reverse('onlinecourse:course_details', args=(course.id,)))
    else:
        return redirect('onlinecourse:login')


def course_details(request, course_id):
    context = {}
    course = get_object_or_404(Course, pk=course_id)
    context['course'] = course
    return render(request, 'onlinecourse/course_details_bootstrap.html', context)


def submit(request, course_id):
    user = request.user
    course = get_object_or_404(Course, pk=course_id)
    enrollment = get_object_or_404(Enrollment, user=user, course=course)
    submission = Submission.objects.create(enrollment=enrollment)

    for key, values in request.POST.items():
        if key.startswith('choice'):
            choice_id = int(values)
            choice = Choice.objects.get(pk=choice_id)
            submission.choices.add(choice)

    submission.save()
    return HttpResponseRedirect(
        reverse('onlinecourse:show_exam_result', args=(course_id, submission.id))
    )


def show_exam_result(request, course_id, submission_id):
    context = {}
    course = get_object_or_404(Course, pk=course_id)
    submission = get_object_or_404(Submission, pk=submission_id)
    selected_ids = submission.choices.values_list('id', flat=True)

    total_score = 0
    for question in course.question_set.all():
        selected_for_question = [
            sid for sid in selected_ids
            if Choice.objects.filter(pk=sid, question=question).exists()
        ]
        if question.is_get_score(selected_for_question):
            total_score += question.grade

    # Build per-question result list for template use
    question_results = []
    for question in course.question_set.all():
        selected_for_question = [
            sid for sid in selected_ids
            if Choice.objects.filter(pk=sid, question=question).exists()
        ]
        question_results.append({
            'question': question,
            'correct': question.is_get_score(selected_for_question),
        })

    context['course'] = course
    context['submission'] = submission
    context['selected_ids'] = selected_ids
    context['total_score'] = total_score
    context['passed'] = total_score >= 80
    context['question_results'] = question_results

    return render(request, 'onlinecourse/exam_result_bootstrap.html', context)
