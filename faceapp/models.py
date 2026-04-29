from django.db import models
from datetime import date

class Student(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    roll_no = models.CharField(max_length=20, unique=True)
    photo = models.ImageField(upload_to="faces/")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.roll_no} - {self.name}"

    class Meta:
        ordering = ['roll_no']

class Attendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    date = models.DateField(default=date.today)  
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('student', 'date')  
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.student.roll_no} - {self.date}"