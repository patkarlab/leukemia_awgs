FROM localhost/leukemia_awgs/base:1
USER 0:0
# oncovi: its packages stand in assets/software/oncovi.packages.tsv
COPY ["/goast/leukemia_awgs_refs/envs/oncovi", "/goast/leukemia_awgs_refs/envs/oncovi/"]
ENV CONDA_DEFAULT_ENV="oncovi"
ENV CONDA_PREFIX="/goast/leukemia_awgs_refs/envs/oncovi"
ENV PATH="/goast/leukemia_awgs_refs/envs/oncovi/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
CMD ["/bin/bash"]
