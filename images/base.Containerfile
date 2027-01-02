FROM scratch
# base.tar: the files of the packages of images/base.packages.tsv, as they are installed on the server
ADD base.tar /
RUN mkdir -p /root /tmp /var/tmp /home /goast && chmod 1777 /tmp /var/tmp \
 && printf 'root:x:0:0:root:/root:/bin/bash\nnobody:x:65534:65534:nobody:/:/sbin/nologin\n' > /etc/passwd \
 && printf 'root:x:0:\nnobody:x:65534:\n' > /etc/group && fc-cache -f
ENV PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=en_IN.UTF-8
CMD ["/bin/bash"]
